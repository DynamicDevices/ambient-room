# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location('monitor_mips', Path(__file__).with_name('check-room-monitor-mips.py'))
calibration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibration)


class MonitorMipCalibrationTests(unittest.TestCase):
    def test_patterns_cover_rgb_and_match_canvas_integer_formula(self):
        for name in ('ramp', 'detail'):
            image = calibration.pattern_image(name)
            self.assertEqual(image.shape, (360, 640, 3))
            self.assertEqual(image.dtype, np.uint8)
            for x, y, c in ((0, 0, 0), (639, 359, 2), (103, 27, 1)):
                expected = ((x + y + c * 43) if name == 'ramp' else
                            (x * 73 + y * 151 + c * 47 + (x * y) % 251)) % 256
                self.assertEqual(int(image[y, x, c]), expected)

    def test_unknown_pattern_and_model_rejected(self):
        with self.assertRaises(ValueError):
            calibration.pattern_image('room-photo')
        with self.assertRaises(ValueError):
            calibration.mip(np.zeros((2, 2, 3)), np.linspace(0, 1, 256), 'fit-screenshot')

    def test_box_mean_and_byte_quantization_are_distinct(self):
        image = np.array([0, .1, .2, .3]).reshape(2, 2, 1)
        transfer = np.linspace(0, 1, 256)
        floating = calibration.mip(image, transfer, 'linear-float')
        inverse = calibration.mip(image, transfer, 'inverse-byte')
        np.testing.assert_allclose(floating, [[[.15]]])
        np.testing.assert_allclose(inverse, [[[38 / 255]]])
        self.assertNotEqual(float(floating[0, 0, 0]), float(inverse[0, 0, 0]))

    def test_standard_encoding_roundtrips_black_and_white(self):
        encoded = np.arange(256) / 255
        transfer = np.where(encoded <= .04045, encoded / 12.92, ((encoded + .055) / 1.055) ** 2.4)
        for value in (0., 1.):
            image = np.full((4, 4, 3), value)
            for model in ('standard-byte', 'inverse-byte', 'linear-float'):
                np.testing.assert_array_equal(calibration.mip(image, transfer, model), np.full((2, 2, 3), value))

    def test_error_measure_reports_maximum_not_just_average(self):
        result = calibration.measure(np.array([0., .5]), np.array([0., .75]))
        self.assertEqual(result, {'max_linear_error': .25, 'mean_linear_error': .125})


if __name__ == '__main__':
    unittest.main()
