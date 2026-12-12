# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('capture_source', ROOT/'scripts/check-room-light-interactions.py')
diagnostic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostic)


class SceneSourceTest(unittest.TestCase):
    def test_explicit_candidate_and_changed_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'scene.js'
            path.write_bytes(b'original candidate')
            expected = hashlib.sha256(path.read_bytes()).hexdigest()
            diagnostic.verify_scene_bundle(expected, path)
            path.write_bytes(b'changed candidate')
            with self.assertRaisesRegex(ValueError, 'selected source'):
                diagnostic.verify_scene_bundle(expected, path)

    def test_default_still_requires_actual_frozen_bundle(self):
        path = ROOT/'public/room3d.bundle.js'
        diagnostic.verify_scene_bundle(hashlib.sha256(path.read_bytes()).hexdigest())
        with self.assertRaises(ValueError):
            diagnostic.verify_scene_bundle('0'*64)

    def test_invalid_identity_symlink_and_nonregular_refused(self):
        for invalid in ('', '0'*63, 'F'*64, None):
            with self.assertRaises(ValueError):
                diagnostic.verify_scene_bundle(invalid)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'scene.js'
            path.write_bytes(b'candidate')
            link = Path(temporary)/'link.js'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                diagnostic.verify_scene_bundle(hashlib.sha256(b'candidate').hexdigest(), link)
            with self.assertRaises((ValueError, OSError)):
                diagnostic.verify_scene_bundle('0'*64, Path(temporary))


if __name__ == '__main__':
    unittest.main()
