# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts' / 'guest'))
from room_compositor import display_rgb
from room_native_compositor import NativeReferenceBands
import room_light_incremental_test as fixtures

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeReferenceTest(fixtures.IncrementalTest):
    def load(self, **overrides):
        overrides.update(backend='rust', native_executable=BINARY)
        response = super().load(**overrides)
        self.addCleanup(response.close)
        return response

    def test_signed_unit_weights_skip_multiply_and_match_ordered_float64_reference(self):
        rng = np.random.default_rng(42)
        self.coefficients[:] = rng.uniform(-1, 1, self.coefficients.shape).astype('<f4')
        self.pack()
        response = self.load()
        weights = np.zeros(28, dtype=np.float64)
        weights[1], weights[2], weights[3] = 1, -1, .75
        initial = rng.uniform(2, 4, self.coefficients.shape[1:]).astype(np.float64)
        expected = initial.copy()
        for index in (1, 2, 3):
            expected += np.multiply(self.coefficients[index], weights[index], dtype=np.float64)
        actual = initial.copy()
        with patch('room_light_incremental.np.multiply', wraps=np.multiply) as multiply:
            response._add(actual, weights)
        self.assertEqual(multiply.call_count, 0, 'all weighted accumulation belongs to Rust')
        self.assertEqual(actual.tobytes(), expected.tobytes())
        self.assertEqual(response.stats['blocks_read'], 3)

    def test_negative_incremental_roundoff_rebases_before_commit(self):
        self.coefficients[:] = 0
        self.coefficients[0] = np.float32(1e16)
        self.coefficients[1] = -self.coefficients[0]
        self.coefficients[2] = 1
        self.pack()
        response = self.load()
        for mask in (2, 3, 1):
            response.render(mask, '#000000')
            self.assertTrue(np.all(response.snapshot().linear >= 0))
        self.assertEqual(response.stats['rebases'], 1)
        np.testing.assert_array_equal(response.snapshot().linear, 0)

    def test_close_cannot_silently_restart_reference_child(self):
        response = self.load()
        response.render(0, '#000000')
        child = response._native.process
        response.close()
        self.assertIsNotNone(child.poll())
        with self.assertRaises(RuntimeError):
            response.render(0, '#000000')


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeReferenceKernelTest(unittest.TestCase):
    def test_shared_float32_matches_pipe_order_exactly(self):
        rng = np.random.default_rng(20261212)
        with NativeReferenceBands(BINARY, 1.05) as native, NativeReferenceBands(BINARY, 1.05, shared=False) as pipe:
            for h, w in ((1, 1), (2, 17), (32, 1920)):
                base = np.full((h, w, 3), 2., np.float64)
                values = rng.uniform(-.25, .25, base.shape).astype('<f4')
                for weight in (1., -1., .75):
                    actual = native.accumulate(base, 1, [(0, 0, weight, values)])
                    expanded = pipe.accumulate(base, 1, [(0, 0, weight, values)])
                    self.assertEqual(actual.tobytes(), expanded.tobytes())
                    self.assertEqual(native.display(actual).tobytes(), pipe.display(expanded).tobytes())

    def test_shared_refuses_nonfinite_and_releases_fd(self):
        base = np.ones((1, 1, 3), np.float64)
        for invalid in (np.nan, np.inf):
            with self.subTest(invalid=invalid), NativeReferenceBands(BINARY, 1.05) as native:
                fd = native._shared_fd
                with self.assertRaises((ValueError, BrokenPipeError)):
                    native.accumulate(base, 1, [(0, 0, 1., np.full_like(base, invalid))])
                self.assertIsNotNone(native.process.poll())
                with self.assertRaises(OSError):
                    os.fstat(fd)

    def test_shared_partial_generator_failure_resets_without_commit(self):
        base = np.ones((1, 1, 3), np.float64)
        def damaged():
            yield 0, 0, 1., base
            raise ValueError('bad coefficient digest')
        with NativeReferenceBands(BINARY, 1.05) as native:
            with self.assertRaises(ValueError):
                native.accumulate(base, 2, damaged())
            np.testing.assert_array_equal(native.accumulate(base, 0, []), base)

    def test_negative_intermediate_is_not_clipped_or_displayed(self):
        base = np.ones((2, 4, 3), np.float64)
        with NativeReferenceBands(BINARY, 1.05) as native:
            intermediate = native.accumulate(base, 1, [(0, 0, -2., base)])
            np.testing.assert_array_equal(intermediate, -1)
            restored = native.accumulate(base, 0, [])
            np.testing.assert_array_equal(restored, base)
            np.testing.assert_array_equal(native.display(restored), display_rgb(base.astype(np.float32), 1.05))

    def test_cancellation_closes_partial_request_without_reset_wait(self):
        base = np.ones((1, 1, 3), np.float64)
        def cancelled():
            raise KeyboardInterrupt()
            yield
        with NativeReferenceBands(BINARY, 1.05) as native:
            with self.assertRaises(KeyboardInterrupt):
                native.accumulate(base, 1, cancelled())
            self.assertIsNotNone(native.process.poll())


if __name__ == '__main__':
    unittest.main()
