# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_monitor_projector import MonitorProjector
from room_status_cube import CubeStatusProjector
from room_native_compositor import NativeProjection
import test_room_monitor_screen as screen_fixtures

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')
BINDING = dict(scene_sha256='a' * 64, backend_sha256='b' * 64)
CASES = ((MonitorProjector, (48, 74, 4), (1024, 1024, 3)),
         (CubeStatusProjector, (33, 106, 4), (90, 210, 3)))


class ProjectionSelectionTests(unittest.TestCase):
    def test_explicit_native_path_or_explicit_python_reference(self):
        for cls, shape, _ in CASES:
            weights = np.full(shape, .25, np.float32)
            for kwargs in ({}, dict(native_executable='relative'), dict(backend='other'),
                           dict(backend='python', native_executable='/unused')):
                with self.subTest(projector=cls.__name__, kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        cls(weights, **BINDING, allow_fixture=True, **kwargs)
            with self.assertRaises(OSError):
                cls(weights, **BINDING, allow_fixture=True,
                    native_executable='/nonexistent/ambient-room-compositor')
            with cls(weights, **BINDING, allow_fixture=True, backend='python') as reference:
                self.assertIsNone(reference._native)


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeProjectionTests(unittest.TestCase):
    def test_both_projectors_are_byte_exact_for_half_and_float_cubes(self):
        rng = np.random.default_rng(20261211)
        for cls, shape, cube_shape in CASES:
            weights = rng.random(shape, dtype=np.float32)
            weights /= weights.sum(axis=-1, keepdims=True)
            with cls(weights, **BINDING, allow_fixture=True, backend='python') as reference, \
                 cls(weights, **BINDING, allow_fixture=True, native_executable=BINARY) as native:
                for dtype in (np.float16, np.float32):
                    # Dynamic range, zeros and the upper HalfFloat endpoint.
                    cube = rng.uniform(0, 65504, cube_shape).astype(dtype)
                    cube[::3, ::5] = 0
                    cube[::7, ::11] = 65504
                    with self.subTest(projector=cls.__name__, dtype=dtype):
                        expected = reference.project(cube, **BINDING)
                        result = native.project(cube, **BINDING)
                        self.assertEqual(result.tobytes(), expected.tobytes())
                        with self.assertRaises(ValueError):
                            result.setflags(write=True)
                        previous = result.tobytes()
                        native.project(np.zeros_like(cube), **BINDING)
                        self.assertEqual(result.tobytes(), previous)
                        if cls is MonitorProjector:
                            x, y, width, height = native.sampling_region
                            region = cube[y:y+height, x:x+width].copy()
                            self.assertEqual(native.project_region(region, **BINDING).tobytes(), previous)
            self.assertEqual(native._native.process.returncode, 0)

    def test_wrong_binding_and_invalid_cube_do_not_write_to_pipe(self):
        for cls, shape, cube_shape in CASES:
            with cls(np.full(shape, .25, np.float32), **BINDING,
                     allow_fixture=True, native_executable=BINARY) as native:
                cube = np.ones(cube_shape, np.float32)
                expected = native.project(cube, **BINDING).tobytes()
                for key in BINDING:
                    with self.assertRaises(ValueError):
                        native.project(cube, **{**BINDING, key: 'c' * 64})
                for value in (np.nan, np.inf, -1, 65505):
                    cube[0, 0, 0] = value
                    with self.assertRaises(ValueError):
                        native.project(cube, **BINDING)
                cube[0, 0, 0] = 1
                self.assertEqual(native.project(cube, **BINDING).tobytes(), expected)

    def test_wire_rejection_closes_child_without_fallback(self):
        for field in ('samples', 'weights', 'normalization'):
            native = NativeProjection(BINARY)
            self.addCleanup(native.close)
            samples = np.ones((1, 4, 3), np.float32)
            weights = np.full((1, 4), .25, np.float32)
            if field == 'samples': samples[0, 0, 0] = np.nan
            elif field == 'weights': weights[0, 0] = -1
            else: weights[:] = 0
            with self.assertRaises(ValueError):
                native.project(samples, weights)
            self.assertIsNotNone(native.process.returncode)

    def test_protocol_rejects_bad_handshake_and_oversized_count(self):
        for request in (b'WRONG001', b'ARPRJ001' + struct.pack('<I', 1920 * 1080 + 1)):
            reply = subprocess.run([BINARY, '--diagnostic-project-stdio'], input=request,
                                   capture_output=True, timeout=5)
            self.assertNotEqual(reply.returncode, 0)
            self.assertIn(reply.stdout, (b'', b'ARPREADY'))


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeProjectedScreenTests(screen_fixtures.MonitorScreenTests):
    """Existing texture/footprint/background guards through the real kernel."""
    def setUp(self):
        super().setUp()
        self.projector = MonitorProjector(np.full((48, 74, 4), .25, np.float32),
            **self.projection, allow_fixture=True, native_executable=BINARY)
        self.addCleanup(self.projector.close)


if __name__ == '__main__':
    unittest.main()
