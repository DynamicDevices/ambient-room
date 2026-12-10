# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

_path = Path(__file__).resolve().parents[1]/'scripts/finalize-room-animation.py'
_spec = importlib.util.spec_from_file_location('animation_finalizer', _path)
finalizer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(finalizer)


class AnimationFinalizerTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.manifest = dict(schema=1, synthetic_fixture=True, complete=False, case='pets', scene_sha256='0'*64,
                             graphics={}, width=1920, height=1080, exposure=1.05, fps=20, frames=320,
                             active=[], baseline=[], background=None, completed=[])

    def test_incomplete_capture_is_rejected_without_starting_encoder_or_writing_atlas(self):
        (self.root/'capture.json').write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError, 'complete original'):
            finalizer.finalize(self.root)
        self.assertEqual(list(self.root.iterdir()), [self.root/'capture.json'])

    def test_old_scene_is_rejected_before_consuming_assets(self):
        self.manifest.update(complete=True, completed=[{}]*320)
        (self.root/'capture.json').write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError, 'current served scene'):
            finalizer.finalize(self.root)

    def test_linux_memory_fields_and_exact_generated_write_preservation(self):
        memory = finalizer.memory_fields()
        self.assertGreater(memory['VmRSS'], 0)
        self.assertGreaterEqual(memory['VmHWM'], memory['VmRSS'])
        path = self.root/'result.json'
        finalizer.save_exact(path, b'original')
        finalizer.save_exact(path, b'original')
        with self.assertRaises(ValueError):
            finalizer.save_exact(path, b'changed')
        self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
