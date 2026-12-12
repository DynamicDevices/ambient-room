# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_monitor_projector import MonitorProjector
from room_monitor_texture import MonitorTextureSampler
from room_monitor_screen import MonitorScreenRenderer


class MonitorScreenTests(unittest.TestCase):
    def setUp(self):
        self.args = dict(scene_sha256='a' * 64, backend_sha256='b' * 64, context_sha256='c' * 64)
        self.projection = {key: self.args[key] for key in ('scene_sha256', 'backend_sha256')}
        self.projector = MonitorProjector(np.full((48, 74, 4), .25, np.float32),
                                          **self.projection, allow_fixture=True, backend='python')
        left, top, width, height = self.projector.sampling_region
        yy, xx = np.indices((height, width), dtype=np.int32)
        self.x, self.y = (xx + left).ravel(), (yy + top).ravel()
        count = self.x.size
        byte = np.arange(256, dtype=np.float64) / 255
        transfer = np.where(byte <= .04045, byte / 12.92, ((byte + .055) / 1.055) ** 2.4)
        self.sampler = MonitorTextureSampler(np.full(count, .5, np.float32),
            np.full(count, .5, np.float32), np.full(count, 2.5, np.float32),
            np.full((count, 3), .25, np.float32), np.full((count, 3), .25, np.float32),
            transfer, **self.args, allow_fixture=True, backend='python')
        self.black = np.full((1024, 1024, 3), .25, np.float16)

    def screen(self, **kwargs):
        return MonitorScreenRenderer(self.sampler, self.projector, self.black, self.x, self.y,
                                     **self.args, **kwargs)

    def test_composed_region_owns_background_and_removes_previous_texture(self):
        screen = self.screen(allow_fixture=True)
        self.black[:] = 0
        self.x[:] = self.y[:] = 0
        white = np.full((360, 640, 3), 255, np.uint8)
        old = screen.render(white, **self.args)
        np.testing.assert_array_equal(old, np.full((48, 74, 3), .5))
        np.testing.assert_array_equal(screen.render(np.zeros_like(white), **self.args), np.full((48, 74, 3), .25))
        self.assertTrue(np.all(old == .5))
        with self.assertRaises(ValueError):
            old.setflags(write=True)
        with self.assertRaises(ValueError):
            screen.render(white, **{**self.args, 'context_sha256': 'd' * 64})

    def test_refuses_implicit_fixture_and_mismatched_response_background(self):
        with self.assertRaises(ValueError):
            self.screen()
        self.black[:] = .5
        with self.assertRaises(ValueError):
            self.screen(allow_fixture=True)
        self.black[:] = .25
        self.x[:] = self.x[0]
        self.y[:] = self.y[0]
        with self.assertRaises(ValueError):
            self.screen(allow_fixture=True)
