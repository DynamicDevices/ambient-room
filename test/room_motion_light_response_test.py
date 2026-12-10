# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location('motion_light_diagnostic', Path(__file__).resolve().parents[1]/'scripts/check-room-motion-light-response.py')
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


class MotionLightTest(unittest.TestCase):
    def test_sparse_signed_changes_restore_all_terms_without_threshold(self):
        before = np.ones((28, 4, 8, 3), dtype='<f4')
        after = before.copy()
        after[0, 1, 2, 0] = 0
        after[12, 3, 7, 2] = 5
        after[27, 0, 0, 1] = np.nextafter(np.float32(1), np.float32(2))
        restored, metrics = model.roundtrip_strip(before, after)
        np.testing.assert_array_equal(restored, after)
        np.testing.assert_array_equal(before, np.ones_like(before))
        self.assertEqual(metrics['blocks'], 3)
        self.assertEqual(metrics['changed_pixels'], 3)
        self.assertEqual(metrics['rectangle_pixels'], 3)
        self.assertEqual(metrics['raw_bytes'], 3*3*8)

    def test_identical_strip_needs_no_delta_blocks(self):
        before = np.zeros((28, 4, 8, 3), dtype='<f4')
        restored, metrics = model.roundtrip_strip(before, before)
        np.testing.assert_array_equal(restored, before)
        self.assertTrue(all(value == 0 for value in metrics.values()))

    def test_nonfinite_wrong_type_shape_and_bounds_are_refused(self):
        before = np.ones((28, 4, 8, 3), dtype='<f4')
        invalid = before.copy()
        invalid[0, 0, 0, 0] = np.nan
        for after in (invalid, before.astype('<f8'), before[:27], before[:, :, :, :2], None):
            with self.assertRaises(ValueError):
                model.roundtrip_strip(before, after)
        for shape in ((28, 33, 8, 3), (28, 4, 0, 3), (28, 4, 1921, 3)):
            values = np.ones(shape, dtype='<f4')
            with self.assertRaises(ValueError):
                model.roundtrip_strip(values, values)
