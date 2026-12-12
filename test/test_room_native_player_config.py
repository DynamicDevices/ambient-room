# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Prepared player asset admission/ownership, not continuous-room coverage."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
import room_native_player_config as config
from room_light_response import response_key
from room_monitor_projector import MonitorProjector
from room_player_renderer import monitor_context_digest
from room_state import VALUES
from test_room_motion_renderer import NOW,observation
import test_room_player_artwork as fixtures

BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')
SCENE='a'*64


def sha(raw):return hashlib.sha256(raw).hexdigest()


class NativePlayerConfigTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.PreparedArtworkTests(methodName='runTest')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.root=self.fixture.root
        self.snapshot={'schema':1,'records':[observation(channel,'unknown') for channel in VALUES]}
        for row in self.snapshot['records']:
            if row['channel']=='wardrobe.door':row['value']='open'
            if row['channel']=='monitors.soldering':row['value']='music'
        self.geometry=response_key(self.snapshot,NOW,'open')
        graphics={'synthetic':'unit-test-monitor'}
        self.backend=sha(json.dumps(graphics,sort_keys=True,separators=(',',':')).encode())
        self.context=monitor_context_digest(self.snapshot['records'],0.)
        projector=MonitorProjector(np.full((48,74,4),.25,np.float32),scene_sha256=SCENE,
            backend_sha256=self.backend,allow_fixture=True,backend='python')
        left,top,width,height=projector.sampling_region
        yy,xx=np.indices((height,width),dtype=np.int32)
        x,y=(xx+left).ravel(),(yy+top).ravel();count=x.size
        byte=np.arange(256,dtype=np.float64)/255
        arrays=dict(u=np.full(count,.5,dtype='<f4'),v=np.full(count,.5,dtype='<f4'),
            lod=np.full(count,2.5,dtype='<f4'),base=np.full((count,3),.25,dtype='<f4'),
            coefficient=np.full((count,3),.25,dtype='<f4'),
            transfer=np.where(byte<=.04045,byte/12.92,((byte+.055)/1.055)**2.4).astype('<f8'),
            x=x.astype('<i4'),y=y.astype('<i4'),black_cube=np.full((1024,1024,3),.25,dtype='<f2'),
            projection=np.full((48,74,4),.25,dtype='<f4'))
        self.manifest=dict(schema=1,kind='ambient-room-native-player-assets',synthetic_fixture=True,
            scene_sha256=SCENE,geometry_sha256=self.geometry,backend_sha256=self.backend,
            graphics=graphics,context_sha256=self.context,seconds=0.,count=count,
            arrays={name:self.asset(name+'.bin',array.tobytes()) for name,array in arrays.items()},
            artwork=self.asset('artwork.json',json.dumps(self.fixture.manifest).encode()),
            player_source_sha256=self.fixture.sha)

    def asset(self,name,raw):
        (self.root/name).write_bytes(raw)
        return dict(file=name,sha256=sha(raw))

    def load(self,**changes):
        row=self.asset('player.json',json.dumps(self.manifest).encode())
        return config.load_player_parts(row,self.root,**{**dict(expected_scene=SCENE,
            expected_geometry=self.geometry,snapshot=self.snapshot,
            native_executable='/explicit/native',max_asset_bytes=16*1024*1024),**changes})

    def test_exact_context_and_shapes_transfer_owned_parts(self):
        projector=SimpleNamespace(close=Mock());sampler=SimpleNamespace(close=Mock());screen=object()
        with patch.object(config,'MonitorProjector',return_value=projector), \
             patch.object(config,'MonitorTextureSampler',return_value=sampler) as sample, \
             patch.object(config,'MonitorScreenRenderer',return_value=screen):
            parts=self.load()
        self.addCleanup(parts.artwork.close)
        self.assertIs(parts.screen,screen)
        self.assertEqual(parts.artwork.texture(self.fixture.snapshot).shape,(360,640,3))
        projector.close.assert_not_called();sampler.close.assert_not_called()
        self.assertEqual(sample.call_args.kwargs['context_sha256'],self.context)
        self.assertEqual(sample.call_args.kwargs['native_executable'],'/explicit/native')

    def test_wrong_scene_room_phase_backend_and_implicit_fixture_refused_before_children(self):
        original=copy.deepcopy(self.manifest)
        for change in (dict(scene_sha256='e'*64),dict(geometry_sha256='e'*64),
                       dict(context_sha256='e'*64),dict(backend_sha256='e'*64),
                       dict(seconds=.05),dict(synthetic_fixture=False),dict(count=True),dict(extra=True)):
            self.manifest={**copy.deepcopy(original),**change}
            with self.subTest(change=change),patch.object(config,'MonitorProjector') as projector:
                with self.assertRaises(ValueError):self.load()
                projector.assert_not_called()
        self.manifest=original
        changed=copy.deepcopy(self.snapshot);changed['records'][0]['value']='on'
        with patch.object(config,'MonitorProjector') as projector:
            with self.assertRaises(ValueError):self.load(snapshot=changed)
            projector.assert_not_called()

    def test_explicit_canonical_selection_and_unknown_modes_fail_without_fallback(self):
        for value in (True,None,'other'):
            self.manifest['mip_mode']=value
            with self.subTest(value=value),patch.object(config,'MonitorProjector') as projector:
                with self.assertRaisesRegex(ValueError,'mip mode'):self.load()
                projector.assert_not_called()
        self.manifest['mip_mode']='canonical'
        projector=SimpleNamespace(close=Mock())
        with patch.object(config,'MonitorProjector',return_value=projector), \
             patch.object(config,'CanonicalMonitorTextureSampler',side_effect=ValueError('canonical failed')) as canonical, \
             patch.object(config,'MonitorTextureSampler') as legacy:
            with self.assertRaisesRegex(ValueError,'canonical failed'):self.load()
            canonical.assert_called_once();legacy.assert_not_called();projector.close.assert_called_once()

    def test_changed_arrays_and_artwork_refused_before_native_children(self):
        original=copy.deepcopy(self.manifest)
        for name in self.manifest['arrays']:
            self.manifest=copy.deepcopy(original)
            self.manifest['arrays'][name]['sha256']='e'*64
            with self.subTest(array=name),patch.object(config,'MonitorProjector') as projector:
                with self.assertRaises(ValueError):self.load()
                projector.assert_not_called()
        self.manifest=copy.deepcopy(original);self.manifest['artwork']['sha256']='e'*64
        with patch.object(config,'MonitorProjector') as projector:
            with self.assertRaises(ValueError):self.load()
            projector.assert_not_called()
        self.manifest=copy.deepcopy(original)
        self.manifest['arrays']['u']=self.asset('short.bin',b'\0\0')
        with self.assertRaisesRegex(ValueError,'array size'):self.load()

    def test_known_bad_budget_and_relative_executable_refused(self):
        for changes in (dict(max_asset_bytes=True),dict(max_asset_bytes=0),
                        dict(max_asset_bytes=1024*1024),dict(native_executable='relative')):
            with self.subTest(changes=changes),self.assertRaises(ValueError):self.load(**changes)

    def test_partial_sampler_or_screen_assembly_closes_every_owned_part(self):
        for fail in ('sampler','screen'):
            art=SimpleNamespace(close=Mock());projector=SimpleNamespace(close=Mock())
            sampler=SimpleNamespace(close=Mock())
            with self.subTest(fail=fail),patch.object(config,'PreparedPlayerArtwork',return_value=art), \
                 patch.object(config,'MonitorProjector',return_value=projector), \
                 patch.object(config,'MonitorTextureSampler',return_value=sampler,
                    side_effect=ValueError('assembly') if fail=='sampler' else None), \
                 patch.object(config,'MonitorScreenRenderer',side_effect=ValueError('assembly')):
                with self.assertRaisesRegex(ValueError,'assembly'):self.load()
            art.close.assert_called_once();projector.close.assert_called_once()
            if fail=='screen':sampler.close.assert_called_once()

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for actual native screen')
    def test_actual_rust_sampler_projection_and_prepared_png(self):
        parts=self.load(native_executable=BINARY)
        self.addCleanup(parts.artwork.close);self.addCleanup(parts.screen._projector.close)
        self.addCleanup(parts.screen._sampler.close)
        children=[parts.screen._projector._native.process,parts.screen._sampler._native.process]
        self.assertEqual(parts.artwork.texture(self.fixture.snapshot).shape,(360,640,3))
        output=parts.screen.render(np.full((360,640,3),255,np.uint8),scene_sha256=SCENE,
            backend_sha256=self.backend,context_sha256=self.context)
        np.testing.assert_array_equal(output,np.full((48,74,3),.5,np.float32))
        with self.assertRaises(ValueError):
            parts.screen.render(np.zeros((360,640,3),np.uint8),scene_sha256=SCENE,
                backend_sha256=self.backend,context_sha256='e'*64)
        parts.artwork.close();parts.screen._projector.close();parts.screen._sampler.close()
        self.assertTrue(all(child.returncode==0 for child in children))

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for actual native screen')
    def test_actual_canonical_rust_parts_load_from_explicit_manifest(self):
        self.manifest['mip_mode']='canonical'
        self.test_actual_rust_sampler_projection_and_prepared_png()


if __name__=='__main__':unittest.main()
