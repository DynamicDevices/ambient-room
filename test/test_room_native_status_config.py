# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Bounded asset admission/ownership tests, not full-room image coverage."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
import room_native_status_config as config

SCENE='b'*64
GEOMETRY='a'*64
BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


def sha(raw):return hashlib.sha256(raw).hexdigest()


class NativeStatusConfigTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        graphics={'synthetic':'unit-test-projection'}
        self.manifest=dict(schema=1,kind='ambient-room-native-status-assets',synthetic_fixture=True,
            scene_sha256=SCENE,geometry_sha256=GEOMETRY,graphics=graphics,
            backend_sha256=sha(json.dumps(graphics,sort_keys=True,separators=(',',':')).encode()))
        layer=np.zeros((90,210,4),dtype='<f2')
        self.manifest['unknown']=self.asset('unknown.rgba16',layer.tobytes())
        layer[:,:,:]=.5;layer[:,:,3]=1
        self.manifest['unavailable']=self.asset('unavailable.rgba16',layer.tobytes())
        self.manifest['projection']=self.asset('weights.rgba32',
            np.full((33,106,4),.25,dtype='<f4').tobytes())
        self.manifest['motion']=self.asset('motion.json',b'{}')
        self.manifest['reference']=self.asset('reference.json',b'{}')
        self.motion=SimpleNamespace(complete_cycle=True,_phases=dict.fromkeys(range(320)),close=Mock())
        self.projector=SimpleNamespace(close=Mock())

    def asset(self,name,raw):
        (self.root/name).write_bytes(raw)
        return dict(file=name,sha256=sha(raw))

    def load(self,**changes):
        row=self.asset('status.json',json.dumps(self.manifest).encode())
        return config.load_status_parts(row,self.root,**{
            **dict(expected_scene=SCENE,expected_geometry=GEOMETRY,
                   native_executable='/explicit/native',max_asset_bytes=1024*1024),**changes})

    def test_exact_status_parts_transfer_native_ownership(self):
        with patch.object(config,'LinearRegionMotionResponse',return_value=self.motion) as motion, \
             patch.object(config,'CubeStatusProjector',return_value=self.projector):
            parts=self.load()
        self.assertIs(parts.motion,self.motion);self.assertIs(parts.projector,self.projector)
        self.assertEqual(parts.backend_sha256,self.manifest['backend_sha256'])
        self.assertEqual(parts.layers.geometry_sha256,GEOMETRY)
        self.assertFalse(parts.layers._layers['unknown'].flags.writeable)
        self.motion.close.assert_not_called();self.projector.close.assert_not_called()
        self.assertEqual(motion.call_args.kwargs['native_executable'],'/explicit/native')
        self.assertTrue(motion.call_args.kwargs['allow_fixture'])

    def test_context_backend_and_false_fixture_refused_before_children(self):
        original=copy.deepcopy(self.manifest)
        for mutate in (lambda m:m.update(scene_sha256='e'*64),
                       lambda m:m.update(geometry_sha256='e'*64),
                       lambda m:m.update(backend_sha256='e'*64),
                       lambda m:m.update(synthetic_fixture=False),
                       lambda m:m['graphics'].update(synthetic='changed'),
                       lambda m:m.update(unexpected=True)):
            self.manifest=copy.deepcopy(original);mutate(self.manifest)
            with self.subTest(manifest=self.manifest), \
                 patch.object(config,'CubeStatusProjector') as projector, \
                 patch.object(config,'LinearRegionMotionResponse') as motion:
                with self.assertRaises(ValueError):self.load()
                projector.assert_not_called();motion.assert_not_called()

    def test_hashed_payload_changes_and_size_refused_before_children(self):
        original=copy.deepcopy(self.manifest)
        for kind in ('motion','reference','unknown','unavailable','projection'):
            self.manifest=copy.deepcopy(original)
            self.manifest[kind]['sha256']='e'*64
            with self.subTest(kind=kind),patch.object(config,'CubeStatusProjector') as projector:
                with self.assertRaises(ValueError):self.load()
                projector.assert_not_called()
        self.manifest=copy.deepcopy(original)
        self.manifest['unknown']=self.asset('short.rgba16',b'\0\0')
        with self.assertRaisesRegex(ValueError,'array size'):self.load()

    def test_symlink_and_nonfinite_or_transparent_rgb_refused(self):
        (self.root/'linked.rgba16').symlink_to(self.root/'unknown.rgba16')
        original=self.manifest['unknown']
        self.manifest['unknown']={**original,'file':'linked.rgba16'}
        with self.assertRaises(ValueError):self.load()
        for value in (float('nan'),float('inf'),.5):
            layer=np.zeros((90,210,4),dtype='<f2');layer[0,0,0]=value
            self.manifest['unknown']=self.asset('invalid.rgba16',layer.tobytes())
            with self.subTest(value=value),patch.object(config,'CubeStatusProjector') as projector:
                with self.assertRaises(ValueError):self.load()
                projector.assert_not_called()

    def test_region_failure_closes_projector_and_incomplete_cycle_closes_both(self):
        with patch.object(config,'CubeStatusProjector',return_value=self.projector), \
             patch.object(config,'LinearRegionMotionResponse',side_effect=ValueError('bad region')):
            with self.assertRaisesRegex(ValueError,'bad region'):self.load()
        self.projector.close.assert_called_once()
        self.projector.close.reset_mock();self.motion.complete_cycle=False
        with patch.object(config,'CubeStatusProjector',return_value=self.projector), \
             patch.object(config,'LinearRegionMotionResponse',return_value=self.motion):
            with self.assertRaisesRegex(ValueError,'complete ordered'):self.load()
        self.projector.close.assert_called_once();self.motion.close.assert_called_once()

    def test_invalid_budget_and_relative_executable_refused(self):
        for changes in (dict(max_asset_bytes=True),dict(max_asset_bytes=0),
                        dict(native_executable='relative'),dict(max_asset_bytes=1024)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):self.load(**changes)

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for actual native projection')
    def test_actual_rust_projector_can_be_loaded_used_and_closed(self):
        with patch.object(config,'LinearRegionMotionResponse',return_value=self.motion):
            parts=self.load(native_executable=BINARY)
        self.addCleanup(parts.projector.close)
        native=parts.projector._native
        output=parts.projector.project(np.ones((90,210,3),np.float32),
            scene_sha256=SCENE,backend_sha256=self.manifest['backend_sha256'])
        np.testing.assert_array_equal(output,np.ones((33,106,3),np.float32))
        parts.projector.close()
        self.assertEqual(native.process.returncode,0)


if __name__=='__main__':unittest.main()
