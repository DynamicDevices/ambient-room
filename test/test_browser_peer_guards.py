# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
import json
import array
import math
import os
from fractions import Fraction
from pathlib import Path
import signal
import stat
import sys
import tempfile
import time
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

GUEST=Path(__file__).resolve().parents[1]/'scripts/guest'
sys.path.insert(0,str(GUEST))
from browser_room_transport import DeadlineFIFO, read_packet, write_packet, require, sha
spec=importlib.util.spec_from_file_location('browser_peer',GUEST/'browser-room-peer.py')
peer=importlib.util.module_from_spec(spec);spec.loader.exec_module(peer)
peer.require=require
peer.sha=sha


class PeerGuards(unittest.TestCase):
    def test_command_headers_reject_boolean_float_extra_and_wrong_fields(self):
        for kind,fields in [('start',{}),('begin',{}),('state',{}),('clock',{'nonce':'sample'}),('finish',{'frames':320})]:
            good={'schema':1,'kind':kind,**fields}
            peer.command_header(good,kind,**fields)
            bad=[{**good,'schema':True},{**good,'schema':1.0},{**good,'extra':0},
                 {k:v for k,v in good.items() if k!='schema'}]
            if kind=='finish':bad.extend([{**good,'frames':320.0},{**good,'frames':True}])
            for header in bad:
                with self.subTest(header=header),self.assertRaises(ValueError):
                    peer.command_header(header,kind,**fields)

    def test_disconnect_proof_inspects_actual_state_not_filtered_snapshot(self):
        state=SimpleNamespace(lock=threading.RLock(),connected=False,current={'retained':1},received={})
        observer=SimpleNamespace(state=state,snapshot=lambda:{'records':[]})
        self.assertFalse(peer.observer_cleared(observer))
        state.current.clear();state.received['retained']=1
        self.assertFalse(peer.observer_cleared(observer))
        state.received.clear();self.assertTrue(peer.observer_cleared(observer))
        state.connected=True;self.assertFalse(peer.observer_cleared(observer))

    def test_completion_receipt_requires_packet_and_failure_replaces_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'result.json';result={'complete':False,'phase':'decode'}
            with patch.object(peer,'write_packet',create=True,side_effect=BrokenPipeError):
                with self.assertRaises(BrokenPipeError):peer.complete_result(None,path,result)
            self.assertFalse(path.exists());self.assertFalse(result['complete'])
            def ack(*_):self.assertFalse(path.exists())
            with patch.object(peer,'write_packet',create=True,side_effect=ack):
                peer.complete_result(None,path,result)
            self.assertTrue(json.loads(path.read_text())['complete'])
            result.update(complete=False,error_class='OSError')
            peer.save(path,result,failure=True)
            self.assertFalse(json.loads(path.read_text())['complete'])
            link=Path(tmp)/'link';link.symlink_to(path)
            with self.assertRaises(OSError):peer.save(link,result,failure=True)

    def test_mux_video_ticks_restore_exact_twenty_fps_not_annexb_vui(self):
        for ticks in [1,60000,1200000]:
            for index in [0,1,319]:
                pts,base=peer.video_packet_timing(index,ticks)
                self.assertEqual(pts*base,Fraction(index,20))
                frame=SimpleNamespace(width=1920,height=1080,pts=pts,time_base=base)
                self.assertEqual(peer.decoded_video_time(frame,index),Fraction(index,20))
                for change in [{'width':1280},{'height':720},{'pts':None},{'pts':pts+1}]:
                    with self.assertRaises(ValueError):
                        peer.decoded_video_time(SimpleNamespace(**{**vars(frame),**change}),index)
        for index,ticks in [(320,1),(-1,1),(True,1),(0,0),(0,1.0),(0,True)]:
            with self.assertRaises(ValueError):peer.video_packet_timing(index,ticks)

    def test_mux_audio_timeline_preserves_offsets_and_rejects_short_or_invalid_packets(self):
        def packet(dts,pts=None,duration=10,size=10):
            return SimpleNamespace(dts=dts,pts=dts+2 if pts is None else pts,
                                   duration=duration,size=size,time_base=Fraction(1,10))
        packets=[packet(-10),packet(0),packet(10)]
        timeline=peer.audio_timeline(packets,Fraction(3,2))
        self.assertEqual([(t,pts,dts) for t,pts,dts,_ in timeline],
                         [(Fraction(0),2,0),(Fraction(1),12,10)])
        self.assertIs(timeline[0][3],packets[0])  # Retain AAC packet/side data.
        self.assertEqual(packets[0].dts,-10)  # Planning never mutates packets.
        for bad,seconds in [([],1),([packet(0)],2),([packet(0,duration=0)],1),
                            ([packet(0,duration=1210)],1),([packet(0,size=4194305)],1),
                            ([packet(0,duration=True)],1),(packets,17),(packets,0)]:
            with self.subTest(seconds=seconds),self.assertRaises(ValueError):peer.audio_timeline(bad,seconds)

    def test_stage_requires_exact_root_owned_0711_directory(self):
        stage=Mock();stage.parent=Path('/var/lib/ambient-room/diagnostics')
        stage.lstat.return_value=SimpleNamespace(st_uid=0,st_mode=stat.S_IFDIR|0o711)
        peer.validate_stage(stage)
        for mode,uid in [(0o755,0),(0o750,0),(0o777,0),(0o711,1000),(0o700,0)]:
            stage.lstat.return_value=SimpleNamespace(st_uid=uid,st_mode=stat.S_IFDIR|mode)
            with self.assertRaises(PermissionError):peer.validate_stage(stage)
            with self.assertRaises(PermissionError):peer.load_frozen_modules(stage)
        stage.lstat.return_value=SimpleNamespace(st_uid=0,st_mode=stat.S_IFLNK|0o711)
        with self.assertRaises(PermissionError):peer.validate_stage(stage)

    def test_reconnect_needs_a_new_cleared_disconnect_then_connect_then_snapshot(self):
        proof=peer.ReconnectProof()
        proof.note('connect');proof.note('disconnect',True);proof.note('connect')
        baseline=proof.baseline()
        self.assertFalse(proof.recovered(baseline,True))  # Startup retries are not proof.
        proof.note('connect');self.assertFalse(proof.recovered(baseline,True))
        proof.note('disconnect',True);self.assertFalse(proof.recovered(baseline,True))
        proof.note('connect');self.assertFalse(proof.recovered(baseline,False))
        self.assertTrue(proof.recovered(baseline,True))
        baseline=proof.baseline();proof.note('disconnect',False);proof.note('connect')
        self.assertFalse(proof.recovered(baseline,True))

    def budget(self):
        return peer.PeerDeadline(time.time()+60,seconds=.06)

    def test_fifo_open_read_and_backpressured_write_expire_and_close(self):
        for phase in ['open','read','partial','write']:
            with self.subTest(phase=phase),tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'pipe';os.mkfifo(path)
                anchor=None;io=None;budget=self.budget()
                try:
                    with self.assertRaises(TimeoutError):
                        if phase=='open':io=DeadlineFIFO(path,'w',budget.remaining)
                        else:
                            anchor=os.open(path,os.O_RDWR|os.O_NONBLOCK)
                            io=DeadlineFIFO(path,'w' if phase=='write' else 'r',budget.remaining)
                            if phase=='write':
                                while True:write_packet(io,{'test':True},b'x'*65536)
                            else:
                                if phase=='partial':os.write(anchor,b'\0\0')
                                read_packet(io)
                finally:
                    if io is not None:io.close();self.assertIsNone(io.fd)
                    if anchor is not None:os.close(anchor)

    def test_watchdog_interrupts_blocking_io_and_restores_alarm(self):
        before=signal.getsignal(signal.SIGALRM);budget=self.budget();r,w=os.pipe()
        try:
            budget.arm()
            with self.assertRaises(TimeoutError):os.read(r,1)
        finally:
            os.close(r);os.close(w);budget.close()
        self.assertEqual(signal.getsignal(signal.SIGALRM),before)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL),(0.0,0.0))

    def test_wall_expiry_is_checked_even_before_native_stage_limit(self):
        budget=peer.PeerDeadline(time.time()+2.03)
        time.sleep(.04)
        with self.assertRaises(TimeoutError):budget.remaining()

    def test_direct_expiry_disarms_alarm_before_failure_fsync(self):
        budget=peer.PeerDeadline(time.time()+60);budget.arm()
        try:
            budget.end=time.monotonic()-1
            with self.assertRaises(TimeoutError):budget.remaining()
            self.assertEqual(signal.getitimer(signal.ITIMER_REAL),(0.0,0.0))
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'failure.json';real_fsync=os.fsync
                def slow_fsync(fd):time.sleep(.12);real_fsync(fd)
                with patch.object(peer.os,'fsync',side_effect=slow_fsync):
                    peer.save(path,{'complete':False,'error_class':'TimeoutError'},failure=True)
                self.assertEqual(json.loads(path.read_text()),{'complete':False,'error_class':'TimeoutError'})
        finally:budget.close()


@unittest.skipUnless(importlib.util.find_spec('av'), 'existing PyAV required; never install for this fixture')
class PeerMediaFixtures(unittest.TestCase):
    """Synthetic local regression media, NOT accepted artwork or live proof."""
    def test_prepare_mux_and_full_decode_preserve_stereo_and_exact_timeline(self):
        import av
        # Bound fixture generation/decoding, including on an existing guest.
        budget=peer.PeerDeadline(time.time()+200,seconds=180);budget.arm()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                stage=Path(tmp);(stage/'results').mkdir()
                with av.open(str(stage/'accepted.m4a'),'w',format='ipod') as output:
                    stream=output.add_stream('aac',rate=48000);stream.layout='stereo'
                    stream.codec_context.thread_count=1
                    for start in range(0,17*48000,1024):
                        frame=av.AudioFrame(format='fltp',layout='stereo',samples=1024)
                        frame.sample_rate=48000;frame.time_base=Fraction(1,48000);frame.pts=start
                        for channel,frequency in enumerate([220,330]):
                            values=array.array('f',(.1*math.sin(2*math.pi*frequency*(start+i)/48000) for i in range(1024)))
                            frame.planes[channel].update(values.tobytes())
                        for packet in stream.encode(frame):output.mux(packet)
                    for packet in stream.encode():output.mux(packet)
                metadata=peer.prepare_audio(stage)
                self.assertGreaterEqual(metadata['duration_seconds'],16)
                self.assertEqual(len(metadata['levels']),320)
                self.assertTrue(all(max(row)>0 for row in metadata['levels']))
                with av.open(str(stage/'results/actual.h264'),'w',format='h264') as output:
                    stream=output.add_stream('libx264',rate=20);stream.width=1920;stream.height=1080;stream.pix_fmt='yuv420p'
                    stream.codec_context.thread_count=1;stream.options={'preset':'ultrafast','tune':'zerolatency'}
                    for index in range(320):
                        frame=av.VideoFrame(1920,1080,'yuv420p');frame.pts=index;frame.time_base=Fraction(1,20)
                        for channel,plane in enumerate(frame.planes):plane.update(bytes([16 if channel==0 else 128])*plane.buffer_size)
                        for packet in stream.encode(frame):output.mux(packet)
                    for packet in stream.encode():output.mux(packet)
                receipt=peer.mux_decode(stage,320)
                self.assertTrue(receipt['full_decode']);self.assertTrue(receipt['stereo'])
                self.assertEqual(receipt['decoded_video_frames'],320);self.assertEqual(receipt['video_fps'],20)
                self.assertEqual(receipt['sample_rate'],48000);self.assertTrue(all(v>0 for v in receipt['channel_rms']))
                for name in ['preview.mp4','still.png','actual.h264']:
                    raw=(stage/'results'/name).read_bytes()
                    self.assertEqual(receipt[name],{'bytes':len(raw),'sha256':sha(raw)})
                # Correct media without the original measurement must not pass.
                metadata['levels']=[[0,0] for _ in range(320)]
                (stage/'results/audio.json').write_text(json.dumps(metadata))
                with self.assertRaisesRegex(ValueError,'measurement mismatch'):peer.mux_decode(stage,320)
                self.assertFalse((stage/'results/result.json').exists())
        finally:budget.close()


if __name__=='__main__':unittest.main()
