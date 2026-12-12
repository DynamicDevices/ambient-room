# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_monitor_texture import MonitorTextureSampler, _mip_thresholds, _encoded_indices
from room_monitor_projector import MonitorProjector
import test_room_monitor_texture as fixtures
import test_room_monitor_screen as screen_fixtures

BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')
BINDING=dict(scene_sha256='a'*64,backend_sha256='b'*64,context_sha256='c'*64)


class MonitorMipThresholdTests(unittest.TestCase):
    def test_exact_reference_boundaries_neighbours_and_random_values(self):
        for precision,floating,integer in ((4,np.float32,np.uint32),(8,np.float64,np.uint64)):
            thresholds=_mip_thresholds(precision)
            bits=np.concatenate((thresholds-1,thresholds,thresholds+1)).astype(integer)
            samples=np.random.default_rng(42).random(100000).astype(floating)
            values=np.concatenate((bits.view(floating),samples))
            actual=np.searchsorted(thresholds,values.view(integer).astype(np.uint64),side='right')
            np.testing.assert_array_equal(actual,_encoded_indices(values))
            with self.assertRaises(ValueError):thresholds.setflags(write=True)

    def test_default_requires_explicit_native_path_without_fallback(self):
        args=(np.zeros(1,np.float32),np.zeros(1,np.float32),np.full(1,2.5,np.float32),
              np.zeros((1,3),np.float32),np.ones((1,3),np.float32),np.arange(256,dtype=np.float64)/255)
        for kwargs in ({},dict(native_executable='relative'),dict(backend='other'),
                       dict(backend='python',native_executable='/unused')):
            with self.assertRaises(ValueError):
                MonitorTextureSampler(*args,**BINDING,allow_fixture=True,**kwargs)
        with self.assertRaises(OSError):
            MonitorTextureSampler(*args,**BINDING,allow_fixture=True,native_executable='/nonexistent/ambient-room')


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeTextureRegressionTests(fixtures.MonitorTextureTests):
    def sampler(self,**kwargs):
        kwargs.update(backend='rust',native_executable=BINARY)
        sampler=super().sampler(**kwargs)
        self.addCleanup(sampler.close)
        return sampler


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeTextureComparisonTests(unittest.TestCase):
    def test_byte_exact_float32_float64_and_mixed_response_arrays(self):
        rng=np.random.default_rng(20261211)
        for transfer_dtype in (np.float32,np.float64):
            for parameter_dtype in (np.float32,np.float64):
                count=501
                u=rng.random(count).astype(parameter_dtype);u[:3]=[0,.5,1]
                v=rng.random(count).astype(parameter_dtype);v[:3]=[1,.5,0]
                lod=(2+rng.random(count)*.999).astype(parameter_dtype)
                byte=np.arange(256,dtype=transfer_dtype)/255
                transfer=np.where(byte<=.04045,byte/12.92,((byte+.055)/1.055)**2.4)
                transfer[0]=-0.0  # Valid numeric zero must not become the255 code.
                args=(u,v,lod,rng.uniform(.25,100,(count,3)).astype(parameter_dtype),
                      rng.uniform(-.25,2,(count,3)).astype(parameter_dtype),transfer)
                with MonitorTextureSampler(*args,**BINDING,allow_fixture=True,backend='python') as reference, \
                     MonitorTextureSampler(*args,**BINDING,allow_fixture=True,native_executable=BINARY) as native:
                    for texture in (rng.integers(0,256,(360,640,3),dtype=np.uint8),
                                    np.full((360,640,3),255,np.uint8),np.zeros((360,640,3),np.uint8)):
                        expected=reference.render(texture,**BINDING)
                        result=native.render(texture,**BINDING)
                        with self.subTest(transfer=transfer_dtype,parameters=parameter_dtype):
                            self.assertEqual(result.tobytes(),expected.tobytes())
                            with self.assertRaises(ValueError):result.setflags(write=True)
                            before=result.tobytes()
                            native.render(np.zeros_like(texture),**BINDING)
                            self.assertEqual(result.tobytes(),before)
                self.assertEqual(native._native.process.returncode,0)

    def test_wire_rejects_bad_handshake_size_and_precision(self):
        for request in (b'WRONG001',b'ARMTX001'+struct.pack('<IB',0,8),
                        b'ARMTX001'+struct.pack('<IB',1024*1024+1,8),
                        b'ARMTX001'+struct.pack('<IB',1,3)):
            reply=subprocess.run([BINARY,'--diagnostic-monitor-stdio'],input=request,
                                 capture_output=True,timeout=5)
            self.assertNotEqual(reply.returncode,0)
            self.assertEqual(reply.stdout,b'')


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeFilteredScreenTests(screen_fixtures.MonitorScreenTests):
    def setUp(self):
        super().setUp()
        count=len(self.x)
        transfer=self.sampler._transfer
        self.sampler=MonitorTextureSampler(np.full(count,.5,np.float32),np.full(count,.5,np.float32),
            np.full(count,2.5,np.float32),np.full((count,3),.25,np.float32),
            np.full((count,3),.25,np.float32),transfer,**self.args,
            allow_fixture=True,native_executable=BINARY)
        self.projector=MonitorProjector(np.full((48,74,4),.25,np.float32),**self.projection,
            allow_fixture=True,native_executable=BINARY)
        self.addCleanup(self.sampler.close)
        self.addCleanup(self.projector.close)


if __name__=='__main__':unittest.main()
