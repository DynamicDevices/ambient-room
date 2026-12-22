# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Mandatory CI fixtures only: no source, GPU, credentials or network access.
from fractions import Fraction
import ast
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
GUEST=ROOT/'scripts/guest'
sys.path.insert(0,str(GUEST))
try:
    import browser_room_transport as transport
finally:
    sys.path.remove(str(GUEST))


class Native10Tests(unittest.TestCase):
    def test_peer_all_long_phases_keep_original_bounded_lifetimes(self):
        source=GUEST/'browser-room-peer.py';tree=ast.parse(source.read_bytes())
        helper=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='peer_phase_seconds')
        namespace={'require':transport.require}
        exec(compile(ast.Module(body=[helper],type_ignores=[]),str(source),'exec'),namespace)
        phase_seconds=namespace['peer_phase_seconds']
        for mode in ('ten-minute-qualification',transport.NATIVE10_MODE):
            self.assertEqual([phase_seconds(mode,p) for p in ('startup','active','finish')],[150,602,150])
        self.assertEqual([phase_seconds('diagnostic',p) for p in ('startup','active','finish')],[180,None,None])
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run')
        used={n.args[1].value for n in ast.walk(run) if isinstance(n,ast.Call)
              and isinstance(n.func,ast.Name) and n.func.id=='peer_phase_seconds'}
        self.assertEqual(used,{'startup','active','finish'})

    def test_public_audio_levels_are_bounded_and_follow_video_time(self):
        spec=importlib.util.spec_from_file_location('native10_audio_ci',GUEST/'browser_qualification_media.py')
        media=importlib.util.module_from_spec(spec);spec.loader.exec_module(media)
        metadata=dict(accepted_audio_sha256='a'*64,duration_seconds=1,cycle_samples=48000,cycle_sample_rate=48000,
                      levels=[[i/12000,i/12000] for i in range(12000)],source_packet_hashes=['private-fixture'])
        for mode,indices in [('ten-minute-qualification',[3,4,5,6]),(transport.NATIVE10_MODE,[6,8,10,12])]:
            public=media.public_audio_metadata(metadata,3,mode=mode)
            self.assertNotIn('source_packet_hashes',public)
            self.assertEqual(public['levels'],[metadata['levels'][i] for i in indices])
        self.assertEqual(media.public_audio_metadata(metadata,6000,mode=transport.NATIVE10_MODE)['levels'],[])
        with self.assertRaises(Exception):media.public_audio_metadata(metadata,6001,mode=transport.NATIVE10_MODE)

    def test_exact_profile_and_unchanged_legacy(self):
        self.assertEqual(transport.frame_duration_us(transport.NATIVE10_MODE),100000)
        self.assertEqual(transport.qualification_limits(transport.NATIVE10_MODE)['frames'],6000)
        self.assertEqual(transport.qualification_limits(transport.NATIVE10_MODE)['active_seconds'],602)
        self.assertEqual(transport.frame_duration_us(),50000)
        self.assertEqual(transport.qualification_limits('ten-minute-qualification')['frames'],12000)
        with self.assertRaises(Exception):transport.frame_duration_us('unbounded')

    def test_full_timeline_and_mixed_cadence_refusal(self):
        source='a'*64;original=b'CI fixture, not a real observation';payload=b'CI encoded fixture'
        def packet(sequence,duration=100000):
            return dict(schema=1,kind='video',sequence=sequence,pts_us=sequence*duration,
                        duration_us=duration,keyframe=sequence==0,source_sha256=source,
                        observation_sha256=hashlib.sha256(original).hexdigest(),
                        payload_sha256=hashlib.sha256(payload).hexdigest())
        with patch.object(transport,'fresh_observation',return_value={'records':[]}):
            receiver=transport.VideoReceiver(source,1000.,mode=transport.NATIVE10_MODE)
            for sequence in range(6000):
                receiver.remember(original,0)
                ack=receiver.admit(packet(sequence),payload,now_ms=0,mono=1000+sequence/10+0.000001,connected=True)
                self.assertEqual(ack['pts_us'],sequence*100000)
            self.assertEqual(receiver.finish(6000)['frames'],6000)
            receiver=transport.VideoReceiver(source,1000.,mode=transport.NATIVE10_MODE)
            receiver.remember(original,0)
            with self.assertRaises(Exception):
                receiver.admit(packet(0,50000),payload,now_ms=0,mono=1000.,connected=True)

    def test_sender_keeps_stereo_audio_clock_at_ten_fps(self):
        spec=importlib.util.spec_from_file_location('sender_native10_ci',ROOT/'native/scene-port-20261219/native-live-sender.py')
        sender=importlib.util.module_from_spec(spec);spec.loader.exec_module(sender)
        writer=sender.LiveWriter.__new__(sender.LiveWriter)
        writer.fps=10;writer.frame_us=100000;writer.sequence=1;writer.startup_ready=True
        packet=SimpleNamespace();writer.av=SimpleNamespace(Packet=lambda payload:packet)
        writer.vo=object();writer.output=SimpleNamespace(mux=Mock());writer.emit_audio=Mock()
        self.assertEqual(writer.write_frame({'sequence':1,'pts_us':100000,'duration_us':100000,'keyframe':False},b'fixture'),7)
        self.assertEqual(packet.time_base,Fraction(1,1000000));self.assertEqual(packet.duration,100000)
        self.assertEqual([call.args[0] for call in writer.emit_audio.call_args_list],[Fraction(1,10),Fraction(2,10)])
        with self.assertRaises(AssertionError):
            writer.write_frame({'sequence':2,'pts_us':100000,'duration_us':50000,'keyframe':False},b'fixture')
