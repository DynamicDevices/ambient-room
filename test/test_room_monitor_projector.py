# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_monitor_projector import MonitorProjector


class MonitorProjectionTests(unittest.TestCase):
    def setUp(self):
        self.weights = np.full((48, 74, 4), .25, dtype=np.float32)
        self.args = {'scene_sha256': 'a' * 64, 'backend_sha256': 'b' * 64}

    def test_requires_explicit_fixture_source_backend_and_normalized_weights(self):
        with self.assertRaises(ValueError):
            MonitorProjector(self.weights, **self.args)
        for invalid in (self.weights.astype(np.float64), self.weights[:, :-1], self.weights * 2,
                        np.full_like(self.weights, np.nan)):
            with self.assertRaises(ValueError):
                MonitorProjector(invalid, **self.args, allow_fixture=True)

    def test_projection_owns_weights_and_output_and_preserves_uniform_light(self):
        projector = MonitorProjector(self.weights, **self.args, allow_fixture=True, backend='python')
        self.weights[:] = 0
        cube = np.full((1024, 1024, 3), .25, dtype=np.float32)
        output = projector.project(cube, **self.args)
        self.assertEqual(output.shape, (48, 74, 3))
        self.assertTrue(np.all(output == .25))
        self.assertFalse(output.flags.writeable)
        cube[:] = .5
        self.assertTrue(np.all(output == .25))
        with self.assertRaises(ValueError):
            projector.project(cube, **{**self.args, 'scene_sha256': 'c' * 64})
        cube[0, 0, 0] = -1
        with self.assertRaises(ValueError):
            projector.project(cube, **self.args)

    def test_cropped_footprint_is_exact_and_rejects_wrong_shape_or_binding(self):
        projector = MonitorProjector(self.weights, **self.args, allow_fixture=True, backend='python')
        cube = np.random.default_rng(42).random((1024, 1024, 3), dtype=np.float32)
        x, y, w, h = projector.sampling_region
        region = cube[y:y+h, x:x+w].copy()
        np.testing.assert_array_equal(projector.project_region(region, **self.args), projector.project(cube, **self.args))
        with self.assertRaises(ValueError):
            projector.project_region(region[:-1], **self.args)
        with self.assertRaises(ValueError):
            projector.project_region(region, **{**self.args, 'backend_sha256': 'c' * 64})
