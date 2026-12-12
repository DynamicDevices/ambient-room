# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_monitor_texture import MonitorTextureSampler


class MonitorTextureTests(unittest.TestCase):
    def setUp(self):
        self.args = dict(scene_sha256='a' * 64, backend_sha256='b' * 64, context_sha256='c' * 64)
        byte = np.arange(256, dtype=np.float64) / 255
        self.transfer = np.where(byte <= .04045, byte / 12.92, ((byte + .055) / 1.055) ** 2.4)
        self.u = np.array([0, .5, 1], np.float32)
        self.v = np.array([0, .5, 1], np.float32)
        self.lod = np.full(3, 2.5, np.float32)
        self.base = np.full((3, 3), .25, np.float32)
        self.coefficient = np.ones((3, 3), np.float32)

    def sampler(self, **kwargs):
        kwargs.setdefault('backend', 'python')
        return MonitorTextureSampler(self.u, self.v, self.lod, self.base, self.coefficient,
                                     self.transfer, **self.args, **kwargs)

    def test_requires_fixture_and_bound_valid_arrays(self):
        with self.assertRaises(ValueError):
            self.sampler()
        for field, value in (('u', np.array([np.nan] * 3)), ('v', np.array([2.] * 3)),
                             ('lod', np.full(3, 3.)), ('base', np.zeros((2, 3))),
                             ('transfer', np.zeros(256))):
            original = getattr(self, field)
            setattr(self, field, value)
            with self.assertRaises(ValueError):
                self.sampler(allow_fixture=True)
            setattr(self, field, original)

    def test_owns_inputs_outputs_and_context_checks(self):
        sampler = self.sampler(allow_fixture=True)
        texture = np.full((360, 640, 3), 255, np.uint8)
        self.base[:] = 0
        self.transfer[:] = 0
        output = sampler.render(texture, **self.args)
        np.testing.assert_array_equal(output, np.full((3, 3), 1.25, np.float32))
        texture[:] = 0
        np.testing.assert_array_equal(sampler.render(texture, **self.args), np.full((3, 3), .25))
        self.assertTrue(np.all(output == 1.25))
        with self.assertRaises(ValueError):
            output.setflags(write=True)
        for field in self.args:
            with self.assertRaises(ValueError):
                sampler.render(texture, **{**self.args, field: 'd' * 64})
        with self.assertRaises(ValueError):
            sampler.render(texture.astype(np.float32), **self.args)

    def test_vertical_orientation_and_clamped_edges(self):
        sampler = self.sampler(allow_fixture=True)
        texture = np.zeros((360, 640, 3), np.uint8)
        texture[:180] = 255
        result = sampler.render(texture, **self.args)
        np.testing.assert_array_equal(result[0], [.25] * 3)
        np.testing.assert_array_equal(result[-1], [1.25] * 3)

    def test_negative_reconstruction_is_refused_not_clipped(self):
        self.coefficient[:] = -1
        sampler = self.sampler(allow_fixture=True)
        with self.assertRaises(ValueError):
            sampler.render(np.full((360, 640, 3), 255, np.uint8), **self.args)
