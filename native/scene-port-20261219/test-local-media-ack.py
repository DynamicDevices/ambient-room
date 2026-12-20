# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# No GPU/network/media qualification: negative writer/receiver ACK unit cases.
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

spec=importlib.util.spec_from_file_location('local_media',Path(__file__).with_name('local-media-peer.py'))
media=importlib.util.module_from_spec(spec);spec.loader.exec_module(media)


class AckTests(unittest.TestCase):
    def run_case(self, *, reject=False, short=False, pairing=None):
        sent=[]
        receiver=SimpleNamespace(sequence=1,limits={'frames':12000},remember=Mock(return_value='exact'),admit=Mock(return_value={'sequence':0,'pts_us':0,'lag_ms':20}))
        if reject:receiver.admit.side_effect=ValueError('original admission refusal')
        writer=Mock();writer.write.return_value=0 if short else 3
        file=Mock();file.__enter__=Mock(return_value=writer);file.__exit__=Mock(return_value=False)
        destination=Mock();destination.open.return_value=file
        stage=Mock();stage.__truediv__=Mock(return_value=destination)
        header={'observation_sha256':'exact'}
        observation=({'kind':'local_observation','video':header},b'{}')
        video=({'kind':'local_video','video':header if pairing!='mismatch' else {'observation_sha256':'different'},'connected':True},b'abc')
        body=[video] if pairing=='missing' else [observation,observation,video] if pairing=='repeated' else [observation,video]
        packets=iter([({'kind':'begin','origin_us':str(media.time.monotonic_ns()//1000)},b''),*body])
        transport=SimpleNamespace(MAX_ENCODED_BYTES=16*1024*1024,write_packet=lambda _,h:sent.append(h),read_packet=lambda _:next(packets),VideoReceiver=lambda *_args,**_kwargs:receiver)
        with patch.object(media,'check_deadline',lambda _:None),patch.object(media.signal,'setitimer',lambda *_:None):
            with self.assertRaises((ValueError,AssertionError)):
                media.accept({'renderer_binding_sha256':'fixed','mode':'ten-minute-qualification','local_deadline_us':str(media.time.monotonic_ns()//1000+780000000)},None,transport,stage)
        self.assertEqual([h['kind'] for h in sent],['local_ready','local_begun'])
        if reject or pairing:writer.write.assert_not_called()
        else:writer.write.assert_called_once_with(b'abc')

    def test_original_receiver_refusal_emits_no_ack(self):self.run_case(reject=True)
    def test_short_writer_acceptance_emits_no_ack(self):self.run_case(short=True)
    def test_video_without_observation_emits_no_ack(self):self.run_case(pairing='missing')
    def test_mismatched_observation_emits_no_ack(self):self.run_case(pairing='mismatch')
    def test_second_pending_observation_emits_no_ack(self):self.run_case(pairing='repeated')


if __name__=='__main__':unittest.main()
