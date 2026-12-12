# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Entrypoint/resize tests with fake decoding, not actual media qualification."""
import contextlib
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).parents[1] / 'scripts/guest/stream-recovery-1080.py'
spec = importlib.util.spec_from_file_location('tested_recovery_entrypoint', SCRIPT)
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)


class RecoveryEntrypointTests(unittest.TestCase):
    def setUp(self):
        self.opened, self.reformatted, self.videos = [], [], []
        self.dimensions = (2560, 1440)
        owner = self

        class Reader:
            def __init__(self):
                self.video = SimpleNamespace(codec_context=SimpleNamespace(thread_count=99))
                owner.videos.append(self.video)
                self.streams = SimpleNamespace(video=[self.video])

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def decode(self, video):
                owner.assertIs(video, self.video)

                def reformat(**kwargs):
                    owner.reformatted.append(kwargs)
                    return SimpleNamespace(width=kwargs['width'], height=kwargs['height'])

                yield SimpleNamespace(width=owner.dimensions[0], height=owner.dimensions[1], reformat=reformat)

        def open_av(path):
            self.opened.append(path)
            return Reader()

        self.twin = SimpleNamespace(STATES=('on', 'off', 'unknown', 'unavailable'),
            av=SimpleNamespace(open=open_av),
            frame_dimensions=lambda width, height: (
                self.twin.WIDTH if width is None else width,
                self.twin.HEIGHT if height is None else height))
        self.encoder = entry.configure_encoder(self.twin)

    def test_resizes_all_four_baseline_compositions_once(self):
        frames = self.encoder.load_frames(Path('/private/baseline/assets'))
        self.assertIs(self.encoder, self.twin)
        self.assertEqual((self.encoder.WIDTH, self.encoder.HEIGHT), (1920, 1080))
        self.assertEqual(tuple(frames), self.twin.STATES)
        self.assertEqual(self.opened, ['/private/baseline/assets/lamp-' + state + '.png'
                                     for state in self.twin.STATES])
        self.assertEqual(self.reformatted, [dict(width=1920, height=1080, format='yuv420p')] * 4)
        self.assertTrue(all(video.codec_context.thread_count == 1 for video in self.videos))

    def test_accepts_explicit_writer_dimensions(self):
        self.assertEqual(len(self.encoder.load_frames('/private/assets', width=1920, height=1080)), 4)

    def test_rejects_other_output_dimensions_before_open(self):
        for dimensions in ((2560, 1440), (1280, 720), (1920, 720)):
            with self.assertRaises(ValueError):
                self.encoder.load_frames('/private/assets', width=dimensions[0], height=dimensions[1])
        self.assertEqual(self.opened, [])

    def test_rejects_wrong_baseline_dimensions_without_resizing(self):
        self.dimensions = (1920, 1080)
        with self.assertRaises(ValueError):
            self.encoder.load_frames('/private/assets')
        self.assertEqual(self.reformatted, [])

    def test_decoder_failure_is_not_substituted_for_a_valid_frame(self):
        self.encoder.av.open = lambda _: (_ for _ in ()).throw(ValueError('bad image'))
        with self.assertRaises(ValueError):
            self.encoder.load_frames('/private/assets')

    def invoke(self, argv, encoder=None, failure=None):
        output = io.StringIO()
        replacement = SimpleNamespace(main=lambda: None) if encoder is None else encoder
        with patch.object(entry.sys, 'argv', [str(SCRIPT), *argv]), \
             patch.object(entry, 'load_encoder', return_value=replacement, side_effect=failure) as load, \
             contextlib.redirect_stdout(output):
            status = entry.main()
        return status, output.getvalue(), load

    def test_requires_both_recovery_images_before_loading_writer(self):
        for argv in ([], ['--holding-frame', '/private/card.png'],
                     ['--unavailable-frame=/private/card.png']):
            status, _, load = self.invoke(argv)
            self.assertEqual(status, 1)
            load.assert_not_called()

    def test_both_argument_spelling_forms_delegate_once(self):
        for argv in (['--holding-frame', 'h.png', '--unavailable-frame', 'u.png'],
                     ['--holding-frame=h.png', '--unavailable-frame=u.png']):
            calls = []
            status, output, load = self.invoke(argv, SimpleNamespace(main=lambda: calls.append(True)))
            self.assertEqual((status, output, calls), (0, '', [True]))
            load.assert_called_once_with()

    def test_exception_message_and_traceback_are_not_printed(self):
        status, output, _ = self.invoke(['--holding-frame=h.png', '--unavailable-frame=u.png'],
                                       failure=ValueError('private in-memory URL'))
        self.assertEqual(status, 1)
        self.assertEqual(output, 'recovery-failed class=ValueError category=other\n')

    def test_lag_failure_remains_fatal_and_safely_classified(self):
        def fail():
            raise RuntimeError('encoder cannot sustain real time')
        status, output, _ = self.invoke(['--holding-frame=h.png', '--unavailable-frame=u.png'],
                                       SimpleNamespace(main=fail))
        self.assertEqual(status, 1)
        self.assertEqual(output, 'recovery-failed class=RuntimeError category=realtime-lag\n')


if __name__ == '__main__':
    unittest.main()
