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
from room_compositor import LinearSparseCompositor, LinearSprite, RadiancePatch
from room_native_compositor import NativeCompositor, create_compositor


class BackendSelection(unittest.TestCase):
    def test_rust_default_requires_explicit_executable_without_fallback(self):
        base = np.zeros((1, 1, 3), np.float32)
        for kwargs in ({}, {'executable': 'relative-command'}, {'backend': 'other'}):
            with self.assertRaises(ValueError):
                create_compositor(base, **kwargs)
        with self.assertRaises(OSError):
            create_compositor(base, executable='/nonexistent/ambient-room-compositor')

    def test_python_is_an_explicit_reference(self):
        base = np.zeros((1, 1, 3), np.float32)
        self.assertIsInstance(create_compositor(base, backend='python'), LinearSparseCompositor)
        with self.assertRaises(ValueError):
            create_compositor(base, backend='python', executable='/not-used')

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeComparison(unittest.TestCase):
    def setUp(self):
        self.base = np.random.default_rng(42).uniform(.05, 2, (24, 48, 3)).astype(np.float32)

    def test_asset_loader_defaults_use_real_rust(self):
        from room_assets import Cohort
        from room_animation_assets import AnimationAssets
        cohort = Cohort('a' * 64, 'b' * 64, self.base, (), 1.05, 20, 1,
                        self.base.nbytes, True)
        # Loader admission is tested separately; this checks its backend route.
        animation = AnimationAssets.__new__(AnimationAssets)
        animation.background, animation.exposure = self.base, 1.05
        for assets in (cohort, animation):
            with assets.compositor(native_executable=BINARY) as native:
                self.assertIsInstance(native, NativeCompositor)
                np.testing.assert_array_equal(native.render([], 0),
                    LinearSparseCompositor(self.base, 1.05).render([], 0))

    def test_reference_pixels_removal_alpha_tint_and_seam(self):
        python = LinearSparseCompositor(self.base, 1.05)
        rgba = np.full((2, 8, 12, 4), .25, dtype=np.float32)
        rgba[1, ..., :3] = .125
        sprite = LinearSprite(rgba, -4, 3, tint='#57adf1')
        with NativeCompositor(BINARY, self.base) as native:
            for layers, time in [([], 0), ([sprite], 0), ([sprite], .05), ([], .1)]:
                np.testing.assert_array_equal(native.render(layers, time), python.render(layers, time))

    def test_signed_delta(self):
        python = LinearSparseCompositor(self.base, 1.05)
        patch = RadiancePatch(np.full((1, 8, 12, 3), -.025, np.float32), 4, 3,
                              python.background_sha256)
        with NativeCompositor(BINARY, self.base) as native:
            np.testing.assert_array_equal(native.render([patch], 0), python.render([patch], 0))

    def test_large_valid_exposure_on_black(self):
        base = np.zeros((1, 1, 3), np.float32)
        with NativeCompositor(BINARY, base, 4e33) as native:
            np.testing.assert_array_equal(native.render([], 0),
                                          LinearSparseCompositor(base, 4e33).render([], 0))

    def test_context_and_overlap_refusals(self):
        correct = LinearSparseCompositor(self.base).background_sha256
        for token, count in [('00' * 32, 1), (correct, 2)]:
            patch = RadiancePatch(np.zeros((1, 2, 2, 3), np.float32), 0, 0, token)
            with NativeCompositor(BINARY, self.base) as native:
                with self.assertRaises(ValueError):
                    native.render([patch] * count, 0)

    def test_protocol_rejects_truncation_and_oversize(self):
        for data in [b'', b'ARSPRS01', b'ARSPRS01' + struct.pack('<II', 1921, 1080)]:
            result = subprocess.run([BINARY, '--diagnostic-stdio'], input=data,
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b'')
            self.assertLess(len(result.stderr), 100)

    def test_wire_rejects_bad_layers_after_ready(self):
        init = b'ARSPRS01' + struct.pack('<IId', 1, 1, 1.05) + bytes(32) + struct.pack('<3f', .2, .2, .2)
        layer = struct.pack('<BiIII', 0, 0, 0, 1, 1) + bytes(32) + struct.pack('<3f', 1, 1, 1)
        bad_requests = [struct.pack('<I', 0xffffffff), b'\1',
                        struct.pack('<I', 1) + layer + struct.pack('<4f', .1, .1, .1, 2),
                        struct.pack('<I', 1) + layer + struct.pack('<4f', float('nan'), 0, 0, 1),
                        struct.pack('<I', 1) + struct.pack('<BiIII', 1, 0, 0, 2, 1)]
        for request in bad_requests:
            result = subprocess.run([BINARY, '--diagnostic-stdio'], input=init + request,
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b'ARREADY1')
            self.assertLess(len(result.stderr), 100)


if __name__ == '__main__':
    unittest.main()
