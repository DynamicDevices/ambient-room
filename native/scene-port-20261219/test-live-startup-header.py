# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import hashlib
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('sender',Path(__file__).with_name('native-live-sender.py'))
sender=importlib.util.module_from_spec(spec);spec.loader.exec_module(sender)
HEADER=bytes.fromhex('000000016742001f00000168ce')

class StartupTests(unittest.TestCase):
    def test_header_rejects_media_and_missing_configuration(self):
        sender.require_startup_header(HEADER)
        for value in (b'',b'\0\0\1\x67',b'\0\0\1\x68',HEADER+b'\0\0\1\x65frame',b'x'+HEADER,b'x'*4097):
            with self.assertRaises(AssertionError):sender.require_startup_header(value)

    def writer(self,directory):
        w=sender.LiveWriter.__new__(sender.LiveWriter)
        w.config={'mode':'native-ten-minute-10fps'};w.sequence=0;w.audio_count=0;w.output=None;w.startup_ready=False;w.startup_header=None;w.fps=10
        w.audio=NS(streams=NS(audio=[object()]));w.audio_packets=iter([])
        w.trial={'credential':{'name':'youtube_stream_key','path':directory+'/youtube_stream_key','destination_event_id':'event'},'destination':{'event_id':'event'},'ca_file':{'sha256':hashlib.sha256(b'fixture-ca').hexdigest()}}
        return w

    def test_connection_headers_finish_before_any_media_and_no_retry_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            ca=Path(directory)/'ca';ca.write_bytes(b'fixture-ca');calls=[]
            w=self.writer(directory)
            video_stream=NS(codec_context=NS(name='h264',width=1920,height=1080,thread_count=0))
            class Input:
                streams=NS(video=[video_stream])
                def __enter__(self):return self
                def __exit__(self,*args):pass
            class Output:
                def start_encoding(self):calls.append('headers')
                def mux(self,*args):raise AssertionError('No media before origin')
            def open_container(target,*args,**kwargs):
                if kwargs.get('format')=='h264':return Input()
                calls.append('open');return Output()
            w.av=NS(open=open_container);w.original=NS(copy_stream=lambda *_:NS(time_base=None))
            info=NS(st_uid=os.getuid(),st_mode=0o100400)
            with patch.dict(os.environ,{'CREDENTIALS_DIRECTORY':directory}),patch.object(sender,'CA_FILE',str(ca)),patch.object(sender,'regular_bytes',return_value=(b'fixture-key',info)),patch.object(sender,'record_broadcast_attempt',side_effect=lambda *_:calls.append('intent')):
                w.prepare(HEADER)
                self.assertEqual(calls,['intent','open','headers'])
                self.assertTrue(w.startup_ready);self.assertEqual(w.startup_header,HEADER)
                self.assertEqual((w.sequence,w.audio_count),(0,0))
                with self.assertRaises(AssertionError):w.prepare(HEADER)
                self.assertEqual(calls,['intent','open','headers'])
            w=self.writer(directory);w.av=NS(open=open_container);w.original=NS(copy_stream=lambda *_:NS(time_base=None))
            def refused(_):raise OSError('synthetic header refusal')
            with patch.dict(os.environ,{'CREDENTIALS_DIRECTORY':directory}),patch.object(sender,'CA_FILE',str(ca)),patch.object(sender,'regular_bytes',return_value=(b'fixture-key',info)),patch.object(sender,'record_broadcast_attempt'),patch.object(Output,'start_encoding',refused):
                with self.assertRaises(OSError):w.prepare(HEADER)
                self.assertFalse(w.startup_ready)
                with self.assertRaises(AssertionError):w.prepare(HEADER)

    def test_peer_prepare_begin_first_frame_protocol(self):
        # Exercise the actual peer loop with deterministic receiver/writer
        # fixtures. This is CI protocol coverage, not source/media acceptance.
        peer_spec=importlib.util.spec_from_file_location('startup_peer',Path(__file__).with_name('local-media-peer.py'))
        peer=importlib.util.module_from_spec(peer_spec);peer_spec.loader.exec_module(peer)
        header={'sequence':0,'pts_us':0,'observation_sha256':'observation'}
        prepare=({'kind':'prepare_live'},HEADER)
        begin=({'kind':'begin','origin_us':'1000000'},b'')
        observation=({'kind':'local_observation','video':header},b'{}')
        frame=({'kind':'local_video','video':header,'connected':True},b'ab')
        finish=({'kind':'finish','frames':1},b'')
        for packets,refused in (([prepare,begin,observation,frame,finish],False),
                                ([begin],True),([prepare,prepare],True)):
            calls=[];sent=[];packets=iter(packets)
            class Writer:
                startup_ready=False
                def __enter__(self):return self
                def __exit__(self,*_):pass
                def prepare(self,payload):
                    assert not self.startup_ready
                    sender.require_startup_header(payload)
                    calls.append('prepare');self.startup_ready=True
                def write_frame(self,*_):
                    assert self.startup_ready and calls==['prepare','begin']
                    calls.append('frame');return 2
                def finish(self,count):assert count==1
            class Receiver:
                sequence=0;limits={'frames':6000}
                def __init__(self,*_,**__):calls.append('begin')
                def remember(self,*_):return 'observation'
                def admit(self,*_,**__):
                    self.sequence+=1
                    return {'sequence':0,'pts_us':0,'lag_ms':0}
                def finish(self,count):
                    assert count==self.sequence==1
                    return {'frames':count}
            def reply(_,h):
                if h['kind']=='local_live_prepared':
                    self.assertEqual(calls,['prepare'])
                    self.assertEqual(h['frames'],0)
                    self.assertEqual(h['header_sha256'],hashlib.sha256(HEADER).hexdigest())
                if h['kind']=='local_ack':self.assertEqual(calls,['prepare','begin','frame'])
                sent.append(h['kind'])
            transport=NS(read_packet=lambda *_:next(packets),write_packet=reply,
                         VideoReceiver=Receiver,MAX_ENCODED_BYTES=16777216)
            config={'mode':'native-ten-minute-10fps','renderer_binding_sha256':'source','local_deadline_us':str(10**30)}
            with patch.object(peer,'check_deadline'),patch.object(peer.signal,'setitimer'), \
                 patch.object(peer.sys,'stdout',NS(buffer=object())), \
                 patch.object(peer.time,'time',return_value=100.),patch.object(peer.time,'monotonic',return_value=1.):
                if refused:
                    with self.assertRaises(AssertionError):peer.accept(config,NS(),transport,Path('/unused'),writer_factory=Writer)
                else:
                    peer.accept(config,NS(save=lambda *_:None),transport,Path('/unused'),writer_factory=Writer)
            if refused:self.assertNotIn('local_ack',sent)
            else:self.assertEqual(sent,['local_ready','local_live_prepared','local_begun','local_ack','local_complete'])

if __name__=='__main__':unittest.main()
