# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import os
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_canonical_monitor import CanonicalMonitorTextureSampler, NativeDynamicCanonicalMonitor

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')
BINDING = dict(scene_sha256='a'*64, backend_sha256='b'*64, context_sha256='c'*64)


class CanonicalMonitorTests(unittest.TestCase):
    def args(self, dtype=np.float64):
        rng = np.random.default_rng(20261211)
        count = 111
        u, v = rng.random(count).astype(dtype), rng.random(count).astype(dtype)
        u[:3], v[:3] = [0, .5, 1], [1, .5, 0]
        lod = (2 + rng.random(count) * .999).astype(dtype)
        byte = np.arange(256, dtype=np.float64) / 255
        # Shader decoding deliberately differs from canonical mip decoding.
        transfer = np.where(byte <= .04045, byte / 12.92, ((byte + .055) / 1.055) ** 2.4).astype(np.float32)
        return (u, v, lod, np.full((count, 3), .25, dtype),
                rng.uniform(-.1, 2, (count, 3)).astype(dtype), transfer)

    def test_explicit_fixture_backend_and_source_binding_required(self):
        args = self.args()
        for kwargs in ({}, {'backend':'python','native_executable':'/unused'}, {'backend':'fit'}):
            with self.assertRaises(ValueError):
                CanonicalMonitorTextureSampler(*args, **BINDING, **kwargs)
        with CanonicalMonitorTextureSampler(*args, **BINDING, allow_fixture=True, backend='python') as sampler:
            with self.assertRaises(ValueError):
                sampler.render(np.zeros((360, 640, 3), np.uint8), **{**BINDING,'scene_sha256':'d'*64})
            with self.assertRaises(ValueError):
                sampler.render(np.zeros((2, 2, 3), np.uint8), **BINDING)

    @unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR for real native kernel')
    def test_dynamic_rust_response_matches_reference_without_reloading_geometry(self):
        rng=np.random.default_rng(20261212)
        for dtype in (np.float32,np.float64):
            args=self.args(dtype)
            with CanonicalMonitorTextureSampler(*args,**BINDING,allow_fixture=True,backend='python') as geometry:
                native=NativeDynamicCanonicalMonitor(BINARY,geometry._transfer,geometry._base,
                    geometry._coefficient,geometry._blend,geometry._gathers)
                self.addCleanup(native.close)
                pid=native.process.pid
                for index in range(3):
                    base=rng.uniform(.25,1,(111,3)).astype(dtype)
                    coefficient=rng.uniform(-.1,2,(111,3)).astype(dtype)
                    texture=(rng.integers(0,256,(360,640,3),dtype=np.uint8) if index==0
                        else np.full((360,640,3),255 if index==1 else 0,np.uint8))
                    reference_args=(*args[:3],base,coefficient,args[5])
                    with CanonicalMonitorTextureSampler(*reference_args,**BINDING,
                            allow_fixture=True,backend='python') as reference:
                        expected=reference.render(texture,**BINDING)
                        result=native.render(texture,base=base,coefficient=coefficient)
                        np.testing.assert_array_equal(result,expected)
                        self.assertFalse(result.flags.writeable)
                        self.assertEqual(native.process.pid,pid)
                # Invalid local input must not consume any protocol bytes.
                with self.assertRaises(ValueError):
                    native.render(texture,base=np.full((111,3),np.nan),coefficient=coefficient)
                np.testing.assert_array_equal(native.render(texture,base=base,coefficient=coefficient),expected)
                native.close()
                self.assertEqual(native.process.returncode,0)

    @unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR for real native kernel')
    def test_dynamic_rust_rejects_negative_final_output_and_owns_failure(self):
        with CanonicalMonitorTextureSampler(*self.args(),**BINDING,allow_fixture=True,backend='python') as geometry:
            native=NativeDynamicCanonicalMonitor(BINARY,geometry._transfer,geometry._base,
                geometry._coefficient,geometry._blend,geometry._gathers)
            self.addCleanup(native.close)
            with self.assertRaises((ValueError,RuntimeError,EOFError,BrokenPipeError)):
                native.render(np.full((360,640,3),255,np.uint8),
                    base=np.zeros((111,3)),coefficient=np.full((111,3),-1.))
            self.assertIsNotNone(native.process.returncode)

    @unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR for real native kernel')
    def test_rust_matches_independent_canonical_reference_and_closes(self):
        rng = np.random.default_rng(123)
        for dtype in (np.float32, np.float64):
            args = self.args(dtype)
            with CanonicalMonitorTextureSampler(*args, **BINDING, allow_fixture=True, backend='python') as reference, \
                 CanonicalMonitorTextureSampler(*args, **BINDING, allow_fixture=True, native_executable=BINARY) as native:
                process = native._native.process
                for texture in (rng.integers(0, 256, (360, 640, 3), dtype=np.uint8),
                                np.zeros((360, 640, 3), np.uint8), np.full((360, 640, 3), 255, np.uint8)):
                    result = native.render(texture, **BINDING)
                    np.testing.assert_array_equal(result, reference.render(texture, **BINDING))
                    self.assertFalse(result.flags.writeable)
            self.assertIsNotNone(process.poll())


if __name__ == '__main__':
    unittest.main()
