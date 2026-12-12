# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from contextlib import ExitStack
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location('prepared_source_check', Path(__file__).with_name('check-room-monitor-sampling.py'))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class PreparedMonitorSourceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.rgba = np.full((360, 640, 4), 255, np.uint8)
        self.rgba[:, :, :3] = 87
        self.manifest = {'artwork_origin': 'original-source-prepared-bytes', 'mip_mode': 'gpu'}
        self.record = {'original_rgba_file': 'player-original.rgba8',
                       'original_rgba_sha256': hashlib.sha256(self.rgba.tobytes()).hexdigest()}
        (self.root / self.record['original_rgba_file']).write_bytes(self.rgba.tobytes())

    def verify(self, pixels=None):
        with ExitStack() as files:
            return check.verify_original_pixels(files, self.root, self.manifest, self.record, 'player',
                                                 self.rgba[:, :, :3] if pixels is None else pixels)

    def test_exact_original_pixels_admit_and_old_browser_origin_stays_unverified(self):
        self.assertTrue(self.verify())
        self.manifest = {}
        self.assertFalse(self.verify())

    def test_saved_png_pixel_change_rejected_even_with_good_original_digest(self):
        altered = self.rgba[:, :, :3].copy()
        altered[1, 2, 0] += 1
        with self.assertRaisesRegex(ValueError, 'differ from saved PNG'):
            self.verify(altered)

    def test_canonical_admits_but_unknown_modes_and_origins_reject(self):
        self.manifest['mip_mode'] = 'canonical'
        self.assertTrue(self.verify())
        self.manifest['mip_mode'] = 'driver-fit'
        with self.assertRaisesRegex(ValueError, 'known prepared mip mode'):
            self.verify()
        self.manifest['artwork_origin'] = 'untrusted'
        with self.assertRaisesRegex(ValueError, 'known artwork origin'):
            self.verify()

    def test_substituted_digest_extent_name_or_alpha_reject(self):
        self.record['original_rgba_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.verify()
        self.record['original_rgba_file'] = '../other.rgba8'
        with self.assertRaisesRegex(ValueError, 'exact prepared source'):
            self.verify()
        self.record['original_rgba_file'] = 'player-original.rgba8'
        self.rgba[0, 0, 3] = 0
        raw = self.rgba.tobytes()
        (self.root / self.record['original_rgba_file']).write_bytes(raw)
        self.record['original_rgba_sha256'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, 'differ from saved PNG'):
            self.verify()
        (self.root / self.record['original_rgba_file']).write_bytes(raw[:-1])
        with self.assertRaisesRegex(ValueError, 'exact-size'):
            self.verify()


if __name__ == '__main__':
    unittest.main()
