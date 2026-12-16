# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts' / 'guest'))
from room_compositor import display_rgb
from room_native_compositor import NativeMotionBands, CompressedMotionCorrection, NativeReferenceBands
from room_lz4 import compress_block
import room_motion_lighting_test as fixtures

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeMotionLoaderTest(fixtures.MotionLightingTest):
    """Run the complete existing loader/immutability/refusal suite using Rust."""
    def load(self, **overrides):
        overrides.update(backend='rust', native_executable=BINARY)
        response = super().load(**overrides)
        self.addCleanup(response.close)
        return response


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeMotionKernelTest(unittest.TestCase):
    def test_shared_mapping_snapshots_borrowed_workspace_and_releases_on_close(self):
        native = NativeMotionBands(BINARY, 1.05)
        mapped = native._shared_map
        try:
            workspace = bytearray(b'original')
            native._write(workspace)
            workspace[:] = b'replaced'
            self.assertEqual(os.pread(native._shared_fd, 8, 0), b'original')
            self.assertEqual(native._shared_written, 8)
            native._shared_written = 48*1024*1024-1
            with self.assertRaises(ValueError):
                native._write(b'ab')
            self.assertEqual(native._shared_written, 48*1024*1024-1)
        finally:
            native.close()
        self.assertTrue(mapped.closed)
        self.assertIsNone(native._shared_fd)
        native.close()

    def test_cpu_independent_display_rounding_at_ci_boundary(self):
        # Exact input from the failing CI runner. Its float32 SIMD power
        # rounded green to 243 while the local/native path produced 242.
        pixel = np.frombuffer(bytes.fromhex('897b07403269fc3ff566f13f'), '<f4')
        baseline = pixel.astype(np.float64).reshape(1, 1, 3)
        expected = np.array([[[243, 242, 242]]], dtype=np.uint8)
        np.testing.assert_array_equal(display_rgb(baseline.astype(np.float32), 1.05), expected)
        with NativeMotionBands(BINARY, 1.05) as native:
            # Force the dirty-pixel display transform, not the cached base RGB.
            actual, changed = native.render_band(baseline - .125, expected, 1,
                [(0, 0, 1., np.full_like(baseline, .125))])
        self.assertEqual(changed, 1)
        np.testing.assert_array_equal(actual, expected)

    def test_compressed_matches_expanded_for_literal_match_and_large_blocks(self):
        rng = np.random.default_rng(20261212)
        with NativeMotionBands(BINARY, 1.05) as native:
            for h, w in ((1, 1), (1, 2), (2, 17), (8, 255), (32, 1920)):
                baseline = np.full((h, w, 3), 2., np.float64)
                display = display_rgb(baseline.astype(np.float32), 1.05)
                for values in (np.zeros_like(baseline), np.full_like(baseline, .125),
                               rng.uniform(-.25, .25, baseline.shape)):
                    with self.subTest(size=(h, w), zero=not values.any()):
                        encoded = compress_block(values.astype('<f8').tobytes())
                        packed = CompressedMotionCorrection(0, 0, w, h, .5, encoded)
                        compressed, n = native.render_band(baseline, display, 1, [packed])
                        expanded, m = native.render_band(baseline, display, 1, [(0, 0, .5, values)])
                        np.testing.assert_array_equal(compressed, expanded)
                        self.assertEqual(n, m)
                        linear = (baseline+values*.5).astype(np.float32)
                        expected = display_rgb(linear, 1.05)
                        diagnostic = ''
                        mismatch = np.argwhere(compressed != expected)
                        if mismatch.size:
                            y, x, _ = mismatch[0]
                            # Preserve strict equality. Capture enough of a
                            # cross-host failure to reproduce its exact input
                            # and distinguish scalar from vectorised reference.
                            scalar = display_rgb(linear[y:y+1, x:x+1], 1.05)
                            diagnostic = (f'linear_f32_le={linear[y,x].astype("<f4").tobytes().hex()} '
                                f'vector_reference={expected[y,x].tolist()} '
                                f'scalar_reference={scalar[0,0].tolist()} '
                                f'native={compressed[y,x].tolist()}')
                        np.testing.assert_array_equal(compressed, expected, err_msg=diagnostic)

    def test_compressed_f64_reference_preserves_ordered_cancellation(self):
        baseline = np.full((4, 17, 3), 2., np.float64)
        values = np.full_like(baseline, 3.)
        data = compress_block(values.astype('<f8').tobytes())
        corrections = [CompressedMotionCorrection(0, 0, 17, 4, weight, data)
                       for weight in (-1., 1., .125)]
        with NativeReferenceBands(BINARY, 1.05) as native:
            result = native.accumulate(baseline, 3, corrections)
            np.testing.assert_array_equal(result, baseline+values*.125)

    def test_compressed_bad_expansion_trailing_nonfinite_and_offset_close_child(self):
        baseline = np.ones((1, 1, 3), np.float64)
        valid = compress_block(baseline.astype('<f8').tobytes())
        nonfinite = compress_block(np.full_like(baseline, np.nan).astype('<f8').tobytes())
        wrong_size = compress_block(np.ones((1, 2, 3), dtype='<f8').tobytes())
        for data in (valid[:-1], valid+b'\0', nonfinite, wrong_size, b'\x10a\0\0'):
            with self.subTest(data=data), NativeMotionBands(BINARY, 1.05) as native:
                with self.assertRaises((ValueError, BrokenPipeError)):
                    native.render_band(baseline, np.zeros_like(baseline, dtype=np.uint8), 1,
                        [CompressedMotionCorrection(0, 0, 1, 1, 1., data)])
                self.assertIsNotNone(native.process.poll())

    def test_invalid_compressed_record_aborts_without_changing_protocol_position(self):
        baseline = np.ones((1, 1, 3), np.float64)
        display = np.zeros_like(baseline, dtype=np.uint8)
        with NativeMotionBands(BINARY, 1.05) as native:
            with self.assertRaises(ValueError):
                native.render_band(baseline, display, 1,
                    [CompressedMotionCorrection(0, 0, 2, 1, 1., b'x')])
            self.assertIsNone(native.process.poll())
            actual, changed = native.render_band(baseline, display, 0, [])
            np.testing.assert_array_equal(actual, display)
            self.assertEqual(changed, 0)

    def test_strided_readonly_band_and_correction_preserve_exact_wire_pixels(self):
        rng = np.random.default_rng(20261211)
        owner = rng.uniform(.25, 3, (8, 24, 3))
        baseline = owner[::2, 1::2]
        baseline.setflags(write=False)
        display = display_rgb(owner.astype(np.float32), 1.05)[::2, 1::2]
        display.setflags(write=False)
        correction = rng.uniform(-.1, .1, (4, 8, 3))[:, ::2]
        correction.setflags(write=False)
        self.assertFalse(baseline.flags.c_contiguous)
        self.assertFalse(display.flags.c_contiguous)
        self.assertFalse(correction.flags.c_contiguous)
        expected = baseline.copy()
        expected[:, 2:6] += correction * .5
        result = display.copy()
        result[:, 2:6] = display_rgb(expected[:, 2:6].astype(np.float32), 1.05)
        with NativeMotionBands(BINARY, 1.05) as native:
            actual, changed = native.render_band(baseline, display, 1,
                [(2, 0, .5, correction)])
            np.testing.assert_array_equal(actual, result)
            self.assertEqual(changed, 16)
        np.testing.assert_array_equal(baseline, owner[::2, 1::2])

    def test_ordered_f64_weights_dirty_pixels_and_reused_decoder_storage(self):
        rng = np.random.default_rng(77)
        baseline = rng.uniform(.25, 3, (32, 127, 3))
        display = display_rgb(baseline.astype(np.float32), 1.05)
        expected = baseline.copy()
        workspace = np.empty((4, 9, 3), np.float64)

        def corrections():
            for x, y, weight in ((2, 1, -.25), (2, 1, .125), (101, 28, .75)):
                workspace[:] = rng.uniform(-.1, .1, workspace.shape)
                expected[y:y+4, x:x+9] += workspace * weight
                yield x, y, weight, workspace

        with NativeMotionBands(BINARY, 1.05) as native:
            actual, changed = native.render_band(baseline, display, 3, corrections())
            dirty = np.any(expected != baseline, axis=2)
            result = display.copy()
            result[dirty] = display_rgb(expected[dirty].astype(np.float32), 1.05)
            np.testing.assert_array_equal(actual, result)
            self.assertEqual(changed, int(dirty.sum()))
            again, changed = native.render_band(baseline, display, 0, [])
            np.testing.assert_array_equal(again, display)
            self.assertEqual(changed, 0)

    def test_ordered_cancellation_and_no_hidden_negative_clamp(self):
        baseline = np.ones((1, 2, 3), np.float64)
        display = np.full((1, 2, 3), 7, np.uint8)
        correction = np.full((1, 1, 3), 2., np.float64)
        with NativeMotionBands(BINARY, 1.05) as native:
            actual, changed = native.render_band(baseline, display, 2,
                [(0, 0, -1., correction), (0, 0, 1., correction)])
            np.testing.assert_array_equal(actual, display)
            self.assertEqual(changed, 0)
        with NativeMotionBands(BINARY, 1.05) as native:
            with self.assertRaises((ValueError, BrokenPipeError)):
                native.render_band(baseline, display, 1, [(0, 0, -1., correction)])
            self.assertIsNotNone(native.process.poll())

    def test_mismatched_generator_aborts_partial_request_without_restart(self):
        baseline = np.ones((1, 1, 3), np.float64)
        with NativeMotionBands(BINARY, 1.05) as native:
            with self.assertRaises(ValueError):
                native.render_band(baseline, np.zeros((1, 1, 3), np.uint8), 1, [])
            self.assertIsNone(native.process.poll())
            image, changed = native.render_band(baseline, np.zeros((1, 1, 3), np.uint8), 0, [])
            self.assertEqual(changed, 0)
            np.testing.assert_array_equal(image, 0)

    def test_wire_rejects_bad_dimensions_count_and_truncation(self):
        init = b'ARBAND01' + struct.pack('<d', 1.05)
        for request in [b'\1', struct.pack('<III', 1921, 1, 0),
                        struct.pack('<III', 1, 33, 0), struct.pack('<III', 1, 1, 29),
                        struct.pack('<III', 1, 1, 0)]:
            result = subprocess.run([BINARY, '--diagnostic-band-stdio'], input=init + request,
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b'ARBREADY')
            self.assertLess(len(result.stderr), 100)


if __name__ == '__main__':
    unittest.main()
