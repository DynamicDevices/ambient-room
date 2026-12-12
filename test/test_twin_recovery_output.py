# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Verifier contract tests, not real codec or media acceptance."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('recovery_output',
    Path(__file__).parents[1]/'scripts/check-twin-recovery-output.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class RecoveryOutputTests(unittest.TestCase):
    def summary(self):
        return dict(compositions=dict(on=60, off=60, unknown=60, unavailable=60, holding=0),
                    video_frames=240, video_codec='h264', size=[1920,1080],
                    audio_codec='aac', audio_rate=48000, audio_channels=1, video_timing_exact=True,
                    audio_timing_continuous=True, aac_packet_bytes_preserved=True,
                    audio_nonzero=True, audio_duration_sufficient=True)

    def test_complete_contract(self):
        checker.validate(self.summary())

    def test_format_can_be_rejected_before_decode(self):
        checker.validate_format(self.summary())
        for field, value in dict(size=[7680,4320],audio_channels=2,video_codec='hevc').items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                candidate=self.summary(); candidate[field]=value
                checker.validate_format(candidate)

    def test_each_failed_gate_refuses_acceptance(self):
        bad = dict(compositions={}, video_frames=239, video_codec='hevc', size=[2560,1440],
                   audio_codec='mp3', audio_rate=44100, audio_channels=2, video_timing_exact=False,
                   audio_timing_continuous=False, aac_packet_bytes_preserved=False,
                   audio_nonzero=False, audio_duration_sufficient=False)
        for field, value in bad.items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                candidate=self.summary(); candidate[field]=value
                checker.validate(candidate)

    def test_boolean_claims_require_true_not_truthy(self):
        for field in ('video_timing_exact','audio_timing_continuous',
                      'aac_packet_bytes_preserved','audio_nonzero','audio_duration_sufficient'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                candidate=self.summary(); candidate[field]=1
                checker.validate(candidate)

    def test_only_local_regular_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); target=root/'media'; target.touch()
            link=root/'link'; link.symlink_to(target)
            self.assertEqual(checker.regular(target),target)
            for path in (root, link, root/'missing', 'https://example.com/media'):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    checker.regular(path)
