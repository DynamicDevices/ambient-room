# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
import json
import array
import math
import io
import datetime
from contextlib import ExitStack, nullcontext
import os
from fractions import Fraction
from pathlib import Path
import signal
import stat
import subprocess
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
    def test_padded_aac_packet_supports_pyav11_read_only_duration(self):
        from browser_qualification_media import padded_aac_packet
        class Packet:
            def __init__(self,raw):self.raw=raw
            @property
            def duration(self):return 0
            def __bytes__(self):return self.raw
        original=Packet(b'unchanged-aac-access-unit')
        result=padded_aac_packet(SimpleNamespace(Packet=Packet),original,1024,'audio-stream')
        self.assertEqual(bytes(result),bytes(original));self.assertIsNot(result,original)
        self.assertEqual((result.pts,result.dts,result.time_base,result.stream),(1024,1024,Fraction(1,48000),'audio-stream'))
        self.assertEqual(result.duration,0) # Let the codec/muxer derive1024.

    def test_decoded_audio_meter_saturates_overshoot_without_changing_samples(self):
        values=array.array('f',[1.25,-1.5,.1])
        frame=SimpleNamespace(layout=SimpleNamespace(name='stereo'),format=SimpleNamespace(name='fltp'),
                              pts=0,time_base=Fraction(1,48000),sample_rate=48000,samples=3,
                              planes=[values.tobytes(),values.tobytes()])
        audio=SimpleNamespace(codec_context=SimpleNamespace(thread_count=0))
        media=SimpleNamespace(streams=SimpleNamespace(audio=[audio]),decode=lambda _:iter([frame]))
        with patch.dict(sys.modules,{'av':SimpleNamespace(open=lambda _:nullcontext(media))}):
            self.assertEqual(peer.measured_levels('unused',1),[[1.,1.]])
        self.assertEqual(values[0],1.25);self.assertEqual(values[1],-1.5)

    def test_observer_shutdown_joins_captured_real_thread_with_remaining_deadline(self):
        stop=threading.Event()
        thread=threading.Thread(target=lambda:(stop.wait(),time.sleep(.02)))
        client=SimpleNamespace(_thread=thread)
        def close():
            client._thread=None;stop.set()
        thread.start()
        try:
            peer.close_observer(SimpleNamespace(client=client,close=close),peer.PeerDeadline(time.time()+60,seconds=1))
            self.assertFalse(thread.is_alive())
        finally:stop.set();thread.join(timeout=1)

    def test_observer_shutdown_refuses_stuck_real_thread(self):
        stop=threading.Event();thread=threading.Thread(target=stop.wait);thread.start()
        observer=SimpleNamespace(client=SimpleNamespace(_thread=thread),close=lambda:None)
        try:
            with self.assertRaisesRegex(ValueError,'thread did not stop'):
                peer.close_observer(observer,peer.PeerDeadline(time.time()+60,seconds=.03))
            self.assertTrue(thread.is_alive())
        finally:stop.set();thread.join(timeout=1)

    def test_decoded_audio_coverage_rejects_silent_truncated_tail_and_bad_timestamps(self):
        def frame(pts,samples=1024,rate=48000,base=Fraction(1,48000)):
            return SimpleNamespace(pts=pts,samples=samples,sample_rate=rate,time_base=base)
        coverage=peer.AudioCoverage()
        for pts in range(0,16*48000,1024):coverage.admit(frame(pts))
        coverage.finish(Fraction(16))
        # Energy and peak buckets can look identical when the omitted tail is
        # silent; coverage must independently reject its missing samples.
        short=peer.AudioCoverage()
        for pts in range(0,15*48000,1024):short.admit(frame(pts))
        with self.assertRaisesRegex(ValueError,'coverage incomplete'):short.finish(Fraction(16))
        primed=peer.AudioCoverage()
        for pts in range(1024,16*48000,1024):primed.admit(frame(pts))
        primed.finish(Fraction(16))
        for bad in [frame(None),frame(-1),frame(2048),frame(0,rate=0),frame(0,rate=True),frame(0,samples=0),frame(0,base=None)]:
            with self.assertRaises(ValueError):peer.AudioCoverage().admit(bad)
        for bad in [frame(0),frame(2048),frame(1024,rate=44100)]:
            coverage=peer.AudioCoverage();coverage.admit(frame(0))
            with self.assertRaises(ValueError):coverage.admit(bad)

    def test_frozen_loader_success_restores_test_module_bindings(self):
        names=['lamp_state','room_state','lamp_mqtt','room_mqtt','browser_room_transport']
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);stage=base/'stage';stage.mkdir(mode=0o711)
            raw=b'FROZEN_BOUND_MARKER = True\n'
            files={name+'.py':sha(raw) for name in names}
            for name in files:
                (stage/name).write_bytes(raw);(stage/name).chmod(0o644)
            (stage/'closure.json').write_text(json.dumps({'proposal_sha256':'2617289dd76595aad1b598e2a4d8c02666c8181a92c0a532af7cdea3be4d2078',
                'subject':'codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e','files':files}))
            (stage/'closure.json').chmod(0o644)
            lstat=Path.lstat
            def owned(path,*args,**kwargs):
                info=lstat(path,*args,**kwargs);return SimpleNamespace(st_uid=0,st_mode=info.st_mode)
            with patch.object(peer,'Path',side_effect=lambda path:base if path=='/var/lib/ambient-room/diagnostics' else Path(path)),\
                 patch.object(Path,'lstat',owned),patch.dict(sys.modules):
                peer.load_frozen_modules(stage)
                self.assertTrue(all(sys.modules[name].FROZEN_BOUND_MARKER for name in names))

    def test_mocked_peer_command_reconnect_completion_and_start_failure(self):
        # Unit orchestration only: no MQTT, credentials, cgroups or media access.
        from room_state import TOPICS, source
        from browser_room_transport import fresh_observation, video_batch, VIDEO_FIELDS
        for mode,invalid_start in [(m,b) for m in ['diagnostic','ten-minute-qualification'] for b in [False,True]]:
            with self.subTest(invalid_start=invalid_start),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);stage=base/'stage';stage.mkdir();(stage/'results').mkdir()
                ca=base/'ca';ca.write_bytes(b'fixture-ca')
                config=base/'config';config_bytes=json.dumps({'host':'fixture','username':'fixture','topic':TOPICS['lights.tall'],'ca_file':str(ca)}).encode();config.write_bytes(config_bytes)
                audio=b'fixture-audio';(stage/'accepted.m4a').write_bytes(audio);(stage/'accepted.m4a').chmod(0o644)
                hashes={audio:'d914dff4eab0b5999af96974152581fbf35e524175a3f43630939cff02a93bef',
                    config_bytes:'e2249975786a3c4f30878421f1dee30d162941150c9e6d37876600b0e22799d6',
                    b'fixture-ca':'62e376f17588859bdeb4e90d28790dcf31beb5ef38d7c3a66eddd7d1064f6d51'}
                frames=12000 if mode=='ten-minute-qualification' else 320
                closure={'proposal_sha256':'eb583eea32038786105da1bb2771077860da52265bf1c6c75056e690b2caf644','mode':mode,
                    'subject':'codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e',
                    'expires_at':datetime.datetime.fromtimestamp(time.time()+1200,datetime.timezone.utc).isoformat(),
                    'renderer_binding_sha256':'a'*64,'files':{'accepted.m4a':hashes[audio]}}
                (stage/'closure.json').write_text(json.dumps(closure))
                (stage/'closure.json').chmod(0o644)
                credentials=base/'credentials';credentials.mkdir();(credentials/'mqtt-password').write_text('synthetic-fixture-only')
                proc=base/'proc-cgroup';proc.write_text('0::/fixture\n');group=base/'cgroup/fixture';group.mkdir(parents=True)
                for name,value in [('cpu.max','100000 100000'),('memory.max',str(512*1024*1024)),('memory.swap.max','0'),('pids.max','32')]:
                    (group/name).write_text(value)
                at=int(time.time()*1000)-100
                records=[dict(schema=1,channel=channel,value='unknown',source=source(channel),
                    observed_at=datetime.datetime.fromtimestamp(at/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),expires_at=at+90000)
                    for channel in TOPICS if channel!='cheerlights.color']
                state=SimpleNamespace(lock=threading.RLock(),connected=False,current={},received={})
                def connect(*_):state.connected=True;state.current.update({r['channel']:r for r in records});state.received.update({r['channel']:1 for r in records})
                def disconnect(*_):state.connected=False;state.current.clear();state.received.clear()
                client=SimpleNamespace(on_connect=connect,on_disconnect=disconnect,on_message=lambda *_:None,on_subscribe=lambda *_:None,_thread=None)
                def reconnect(*_):client.on_disconnect();client.on_connect()
                client.socket=lambda:SimpleNamespace(version=lambda:'TLSv1.3',shutdown=reconnect)
                observer=SimpleNamespace(client=client,state=state,start=lambda:client.on_connect(),close=Mock(),snapshot=lambda:{'schema':1,'records':records if state.connected else []})
                receiver=Mock();receiver.remember.return_value='b'*64
                receiver.admit.side_effect=[{'sequence':0,'lag_ms':1},{'sequence':1,'lag_ms':1}]
                receiver.sequence=2
                receiver.finish.return_value={'frames':frames,'bytes':2}
                frame_header={key:0 for key in VIDEO_FIELDS};frame_header['kind']='video'
                batch={'schema':1,'kind':'video_batch','frames':[{'header':frame_header,'bytes':1}]}
                commands=[({'schema':True if invalid_start else 1,'kind':'start'},b''),
                    ({'schema':1,'kind':'clock','nonce':'fixture'},b''),({'schema':1,'kind':'begin'},b''),({'schema':1,'kind':'state'},b''),
                    (frame_header,b'x'),(batch,b'y'),({'schema':1,'kind':'finish','frames':frames},b'')]
                packets=[]
                def write(output,header,payload=b''):
                    if header['kind']=='complete':self.assertTrue(json.loads((stage/'results/result.json').read_text())['complete'])
                    if mode=='ten-minute-qualification' and header['kind'] in ['ack','batch_ack']:
                        self.assertEqual(header['audio_levels'],[[.1,.2]]*4)
                    packets.append(header['kind'])
                paths={'/var/lib/ambient-room/diagnostics':base,'/proc/self/cgroup':proc,'/sys/fs/cgroup':base/'cgroup','/opt/ambient-room/tall-lamp.json':config}
                stat_original=Path.stat
                def owned(path,*args,**kwargs):
                    info=stat_original(path,*args,**kwargs);return SimpleNamespace(st_uid=0,st_mode=info.st_mode)
                with ExitStack() as stack:
                    stack.enter_context(patch.object(peer,'Path',side_effect=lambda path:paths.get(str(path),Path(path))))
                    stack.enter_context(patch.object(Path,'stat',owned))
                    stack.enter_context(patch.object(peer.os,'geteuid',return_value=1000))
                    stack.enter_context(patch.object(peer.os,'umask'))
                    stack.enter_context(patch.dict(os.environ,{'CREDENTIALS_DIRECTORY':str(credentials)}))
                    stack.enter_context(patch.multiple(peer,validate_stage=Mock(),PeerDeadline=Mock(),
                        RoomSubscriber=lambda **_:observer,TOPICS=TOPICS,sha=lambda raw:hashes.get(raw,sha(raw)),
                        DeadlineFIFO=Mock(side_effect=lambda *_:io.BytesIO()),read_packet=Mock(side_effect=commands),
                        write_packet=write,fresh_observation=fresh_observation,VideoReceiver=Mock(return_value=receiver),
                        video_batch=video_batch,prepare_audio=Mock(return_value={'accepted_audio_sha256':'f'*64,'duration_seconds':600,'cycle_samples':48000,'cycle_sample_rate':48000,'levels':[[.1,.2]]*12000}),mux_decode=Mock(return_value={'full_decode':True,'stereo':True}),
                        resource_usage=Mock(return_value={}),create=True))
                    status=peer.run(stage)
                receipt=json.loads((stage/'results/result.json').read_text())
                self.assertEqual(status,1 if invalid_start else 0);self.assertEqual(receipt['complete'],not invalid_start)
                if invalid_start:self.assertNotIn('complete',packets)
                else:
                    self.assertEqual(packets,['ready','clock','state','state','ack','batch_ack','complete'])
                    source_receipt=json.loads((stage/'results/source.json').read_text())
                    self.assertTrue(source_receipt['disconnect_cleared']);self.assertEqual(source_receipt['connect_generation'],3)
                    receiver.finish.assert_called_once_with(frames);observer.close.assert_called_once()

    def test_long_mode_never_uses_legacy600second_grant(self):
        closure={'subject':'codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e','proposal_sha256':'2617289dd76595aad1b598e2a4d8c02666c8181a92c0a532af7cdea3be4d2078'}
        self.assertTrue(peer.admitted_grant(closure))
        closure['mode']='ten-minute-qualification';self.assertFalse(peer.admitted_grant(closure))
        closure['proposal_sha256']='eb583eea32038786105da1bb2771077860da52265bf1c6c75056e690b2caf644'
        self.assertTrue(peer.admitted_grant(closure))
        closure['subject']='other';self.assertFalse(peer.admitted_grant(closure))

    def test_packet_copy_supports_existing_and_modern_pyav_without_reencoding(self):
        source=object();copied=object()
        modern=Mock(return_value=copied);legacy=Mock(return_value=copied)
        self.assertIs(peer.copy_stream(SimpleNamespace(add_stream_from_template=modern,add_stream=legacy),source),copied)
        modern.assert_called_once_with(source);legacy.assert_not_called()
        self.assertIs(peer.copy_stream(SimpleNamespace(add_stream=legacy),source),copied)
        legacy.assert_called_once_with(template=source)
        with self.assertRaises(RuntimeError):
            peer.copy_stream(SimpleNamespace(add_stream_from_template=Mock(side_effect=RuntimeError('copy failed')),add_stream=legacy),source)
        self.assertEqual(legacy.call_count,1)  # No retry or re-encode fallback.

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
            self.assertFalse(json.loads(path.read_text())['complete']);self.assertFalse(result['complete'])
            path.unlink()  # Discard only this test-owned receipt for a new case.
            def ack(*_):self.assertTrue(json.loads(path.read_text())['complete'])
            with patch.object(peer,'write_packet',create=True,side_effect=ack):
                peer.complete_result(None,path,result)
            self.assertTrue(json.loads(path.read_text())['complete'])
            result.update(complete=False,error_class='OSError')
            peer.save(path,result,failure=True)
            self.assertFalse(json.loads(path.read_text())['complete'])
            link=Path(tmp)/'link';link.symlink_to(path)
            with self.assertRaises(OSError):peer.save(link,result,failure=True)

    def test_completion_never_sends_ack_if_persistence_fails(self):
        with patch.object(peer,'save',side_effect=OSError('disk full')), \
             patch.object(peer,'write_packet',create=True) as send:
            result={'complete':False}
            with self.assertRaises(OSError):peer.complete_result(None,Path('/unused/result'),result)
            send.assert_not_called();self.assertFalse(result['complete'])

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
    def test_short_final_aac_packet_has600seconds_of_padded_contiguous_copied_audio(self):
        self.exercise_short_final_aac_packet(20,'ten-minute-qualification')

    def test_native10_short_final_aac_packet_preserves600second_original_audio(self):
        self.exercise_short_final_aac_packet(10,'native-ten-minute-10fps')

    def exercise_short_final_aac_packet(self,fps,mode):
        import av
        import browser_qualification_media as media
        frames=fps*600
        budget=peer.PeerDeadline(time.time()+550,seconds=500);budget.arm()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                stage=Path(tmp);(stage/'results').mkdir()
                # The existing CI ffmpeg encoder explicitly trims by sample
                # count. PyAV19's encoder/mux combination padded this fixture
                # itself, so it never exercised the claimed short final packet.
                subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
                    'aevalsrc=0.1*sin(2*PI*220*t)|0.1*sin(2*PI*330*t):s=48000',
                    '-af','atrim=end_sample='+str(800*1024+512),'-c:a','aac','-threads','1',
                    str(stage/'accepted.m4a')],check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                with av.open(str(stage/'accepted.m4a')) as source:
                    original_packets=[p for p in source.demux(source.streams.audio[0]) if p.size]
                    self.assertEqual(original_packets[-1].duration,512)
                metadata=media.prepare_long_audio(stage,peer.save,peer.copy_stream,peer.measured_levels)
                self.assertEqual(metadata['final_padding_samples_in_cycle'],512)
                self.assertEqual(len(metadata['levels']),12000);self.assertEqual(metadata['copied_packets'],28125)
                self.assertTrue(all(max(row)>0 for row in metadata['levels']))
                self.assertEqual(metadata['accepted_audio_sha256'],sha((stage/'accepted.m4a').read_bytes()))
                coverage=peer.AudioCoverage();digest=__import__('hashlib').sha256();count=0
                with av.open(str(stage/'results/audio-timeline.m4a')) as decoded:
                    decoded.streams.audio[0].codec_context.thread_count=1
                    for frame in decoded.decode(decoded.streams.audio[0]):coverage.admit(frame)
                coverage.finish(Fraction(600));self.assertEqual(coverage.samples,600*48000)
                with av.open(str(stage/'results/audio-timeline.m4a')) as copied:
                    for packet in copied.demux(copied.streams.audio[0]):
                        if packet.size:
                            self.assertEqual(packet.time_base,Fraction(1,48000))
                            self.assertEqual(packet.pts,count*1024);self.assertEqual(packet.dts,count*1024)
                            self.assertEqual(packet.duration,1024)
                            media.packet_digest(digest,packet);count+=1
                self.assertEqual(count,28125);self.assertEqual(digest.hexdigest(),metadata['packet_payload_digest'])
                # Encode one synthetic IDR and repeat its immutable AnnexB bytes.
                # This exercises every streaming mux/decode packet without costly
                # repeated synthetic encoding, and is never a scene fidelity proof.
                with av.open(str(stage/'one.h264'),'w',format='h264') as output:
                    stream=output.add_stream('libx264',rate=fps)
                    stream.codec_context.width=1920;stream.codec_context.height=1080
                    stream.codec_context.pix_fmt='yuv420p';stream.codec_context.thread_count=1
                    stream.codec_context.options={'preset':'ultrafast','tune':'zerolatency'}
                    frame=av.VideoFrame(1920,1080,'yuv420p')
                    for plane in frame.planes:plane.update(bytes(plane.buffer_size))
                    frame.pts=0;frame.time_base=Fraction(1,fps)
                    for packet in stream.encode(frame):output.mux(packet)
                    for packet in stream.encode():output.mux(packet)
                encoded=(stage/'one.h264').read_bytes()
                with (stage/'results/actual.h264').open('wb') as output:
                    for _ in range(frames):output.write(encoded)
                result=peer.mux_decode(stage,frames,mode)
                self.assertTrue(result['full_decode']);self.assertTrue(result['stereo'])
                self.assertEqual(result['decoded_video_frames'],frames)
                self.assertEqual(result['video_fps'],fps)
                self.assertEqual(result['decoded_audio_samples'],600*48000)
                self.assertEqual(result['decoded_audio_end_seconds'],600)
                # Check the combined file's real timestamps and original AAC
                # packet payload, independently of the source timeline file.
                counts=[0,0];combined_digest=__import__('hashlib').sha256()
                with av.open(str(stage/'results/preview.mp4')) as combined:
                    for packet in combined.demux():
                        if not packet.size:continue
                        if packet.stream.type=='video':
                            self.assertEqual(packet.pts*packet.time_base,Fraction(counts[0],fps))
                            self.assertEqual(packet.dts*packet.time_base,Fraction(counts[0],fps))
                            counts[0]+=1
                        elif packet.stream.type=='audio':
                            media.packet_digest(combined_digest,packet);counts[1]+=1
                self.assertEqual(counts,[frames,28125])
                self.assertEqual(combined_digest.hexdigest(),metadata['packet_payload_digest'])
                with self.assertRaises(ValueError):media.mux_long(stage,frames-1,peer.copy_stream,peer.video_packet_timing,mode=mode)
        finally:budget.close()

    def test_prepare_mux_and_full_decode_preserve_stereo_and_exact_timeline(self):
        import av
        # Bound fixture generation/decoding, including on an existing guest.
        budget=peer.PeerDeadline(time.time()+200,seconds=180);budget.arm()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                stage=Path(tmp);(stage/'results').mkdir()
                with av.open(str(stage/'accepted.m4a'),'w',format='ipod') as output:
                    stream=output.add_stream('aac',rate=48000);stream.codec_context.layout='stereo'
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
