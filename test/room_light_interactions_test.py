# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
from pathlib import Path
import unittest

import numpy as np

_path = Path(__file__).resolve().parents[1]/'scripts/check-room-light-interactions.py'
_spec = importlib.util.spec_from_file_location('light_interactions', _path)
model = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(model)


class LightInteractionsTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.base = rng.random((2, 4, 3), dtype=np.float32)
        self.lamps = rng.random((4, 2, 4, 3), dtype=np.float32)
        self.linear = rng.random((3, 2, 4, 3), dtype=np.float32)
        self.square = rng.random((3, 2, 4, 3), dtype=np.float32)
        self.cross = rng.random((4, 3, 2, 4, 3), dtype=np.float32)
        self.neutral = rng.random((2, 4, 3), dtype=np.float32)+3

        def truth(mask, color):
            if color == 'unknown':
                return self.neutral + sum((self.lamps[lamp]*.7 for lamp in range(4) if mask & (1 << lamp)), start=np.zeros_like(self.base))
            amounts = model.linear_color(color)
            value = self.base.copy()
            for lamp in range(4):
                if mask & (1 << lamp):
                    value += self.lamps[lamp]
            for rgb, amount in enumerate(amounts):
                value += amount*self.linear[rgb]+amount**2*self.square[rgb]
                for lamp in range(4):
                    if mask & (1 << lamp):
                        value += amount*self.cross[lamp, rgb]
            return value
        self.truth = truth
        self.samples = {'base': truth(0, '#000000'), 'unknown-base': truth(0, 'unknown')}
        for lamp in range(4):
            self.samples[f'lamp-{lamp}'] = truth(1 << lamp, '#000000')
            self.samples[f'unknown-lamp-{lamp}'] = truth(1 << lamp, 'unknown')
        for rgb, (full, half) in enumerate(zip(('#ff0000', '#00ff00', '#0000ff'), ('#800000', '#008000', '#000080'))):
            self.samples[f'full-{rgb}'] = truth(0, full)
            self.samples[f'half-{rgb}'] = truth(0, half)
            for lamp in range(4):
                self.samples[f'cross-{lamp}-{rgb}'] = truth(1 << lamp, full)

    def test_all_lamp_masks_mixed_colors_recover_independent_polynomial(self):
        self.assertEqual(len(self.samples), 28)
        for mask in range(16):
            for color in ('#83c5ff', '#ffb76b', '#00ff80', '#ffffff', '#000000', 'unknown'):
                np.testing.assert_allclose(model.predict(self.samples, mask, color), self.truth(mask, color), rtol=2e-6, atol=2e-6)

    def test_cross_terms_and_unknown_neutral_are_not_silently_discarded(self):
        changed = dict(self.samples)
        for lamp in range(4):
            for rgb in range(3):
                changed[f'cross-{lamp}-{rgb}'] = self.samples[f'lamp-{lamp}']+self.samples[f'full-{rgb}']-self.base
        self.assertGreater(float(np.max(np.abs(model.predict(changed, 15, '#83c5ff')-self.truth(15, '#83c5ff')))), .1)
        self.assertFalse(np.array_equal(model.predict(self.samples, 0, 'unknown'), model.predict(self.samples, 0, '#000000')))

    def test_color_conversion_and_invalid_masks_colors(self):
        np.testing.assert_allclose(model.linear_color('#808080'), [.2158605]*3, rtol=1e-6)
        for mask in (-1, 16, True, 1.0):
            with self.assertRaises(ValueError):
                model.predict(self.samples, mask, '#ffffff')
        for color in ('red', '#ff', '#gggggg', None):
            with self.assertRaises(ValueError):
                model.predict(self.samples, 0, color)


if __name__ == '__main__':
    unittest.main()
