# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location('motion_proof', Path(__file__).resolve().parents[1] / 'scripts/check-room-motion-proof.py')
proof = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof)


class MotionProofAssetTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def record(self, value):
        path = self.root / 'tile.npy'
        np.save(path, value)
        return {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    def test_digest_verified_bytes_are_immutable(self):
        record = self.record(np.ones((2, 3, 3), dtype='<f4'))
        loaded = proof.load_array(self.root, record, (2, 3, 3))
        self.assertTrue(np.all(loaded == 1))
        with self.assertRaises(ValueError):
            loaded.setflags(write=True)

    def test_corruption_and_wrong_shape_fail(self):
        record = self.record(np.zeros((2, 3, 3), dtype='<f4'))
        with self.assertRaises(ValueError):
            proof.load_array(self.root, record, (3, 2, 3))
        record['sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            proof.load_array(self.root, record, (2, 3, 3))

    def test_nonfinite_wrong_dtype_and_pickle_fail(self):
        for value in (np.array([np.nan], dtype='<f4'), np.array([1], dtype='<f8'),
                      np.array([{'not': 'data'}], dtype=object)):
            with self.subTest(dtype=str(value.dtype)):
                with self.assertRaises(ValueError):
                    proof.load_array(self.root, self.record(value), (1,))

    def test_traversal_and_symlink_fail(self):
        record = self.record(np.zeros((1,), dtype='<f4'))
        for name in ('../tile.npy', str(self.root / 'tile.npy')):
            with self.assertRaises(ValueError):
                proof.load_array(self.root, {**record, 'file': name}, (1,))
        (self.root / 'link.npy').symlink_to(self.root / 'tile.npy')
        with self.assertRaises(ValueError):
            proof.load_array(self.root, {**record, 'file': 'link.npy'}, (1,))
