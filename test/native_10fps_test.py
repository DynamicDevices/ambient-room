# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Mandatory CI fixtures only: no source, GPU, credentials or network access.
from fractions import Fraction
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
        writer.fps=10;writer.frame_us=100000;writer.sequence=1
        packet=SimpleNamespace();writer.av=SimpleNamespace(Packet=lambda payload:packet)
        writer.vo=object();writer.output=SimpleNamespace(mux=Mock());writer.emit_audio=Mock()
        self.assertEqual(writer.write_frame({'sequence':1,'pts_us':100000,'duration_us':100000,'keyframe':False},b'fixture'),7)
        self.assertEqual(packet.time_base,Fraction(1,1000000));self.assertEqual(packet.duration,100000)
        self.assertEqual([call.args[0] for call in writer.emit_audio.call_args_list],[Fraction(1,10),Fraction(2,10)])
        with self.assertRaises(AssertionError):
            writer.write_frame({'sequence':2,'pts_us':100000,'duration_us':50000,'keyframe':False},b'fixture')
