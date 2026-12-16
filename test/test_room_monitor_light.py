# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Synthetic package/ownership tests, not actual room or live acceptance."""
import copy
import importlib.util
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_animation_assets import _sha
from room_light_response import response_key
from room_monitor_light import MONITOR_HELD_OUT, load_monitor_light
from room_state import VALUES, MAX_AGE
from test_room_motion_renderer import NOW, observation

BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


class MonitorLightAdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.snapshot={'schema':1,'records':[observation(channel,'unknown') for channel in VALUES]}
        records={row['channel']:row for row in self.snapshot['records']}
        records['wardrobe.door']['value']='open';records['monitors.soldering']['value']='music'
        records['cheerlights.color']['value']='#ffffff'
        for name in ('tall','small','soldering','ceiling'):records['lights.'+name]['value']='off'
        source=b'original synthetic monitor light test source'
        self.graphics={'renderer':'synthetic offline test fixture'}
        self.scene=_sha(source);self.geometry=response_key(self.snapshot,NOW,'open')
        self.backend=_sha(json.dumps(self.graphics,sort_keys=True,separators=(',',':')).encode())
        self.qualification=dict(kind='ambient-room-monitor-light-response-check',
            scene_sha256=self.scene,all_references_passed=True,
            held_out=[dict(id=name,mask=mask,color=color,max_display_error=0,
                cube_max_display_error=0,cube_channels_over_1=0,channels_over_1=0,native_equals_python=True)
                for name,mask,color in MONITOR_HELD_OUT])
        qualification=json.dumps(self.qualification).encode()
        self.save('qualification.json',qualification)
        self.planes=np.zeros((28,5,1920,3),'<f4')
        vectors=self.planes.reshape(28,-1,3)
        total=2+125*73
        vectors[0,0]=.25;vectors[0,1]=.1;vectors[0,2:total]=.25
        vectors[1,0]=.1;vectors[1,1]=.05;vectors[1,2:total]=.1
        arrays={'planes':self.planes,'u':np.array([.5],'<f4'),'v':np.array([.5],'<f4'),
            'lod':np.array([2.5],'<f4'),'transfer':np.arange(256,dtype='<f8')/255,
            'x':np.array([450],'<i4'),'y':np.array([520],'<i4'),
            'projection':np.full((48,74,4),.25,'<f4')}
        self.manifest=dict(schema=1,kind='ambient-room-native-monitor-light-assets',synthetic_fixture=True,
            scene_sha256=self.scene,geometry_sha256=self.geometry,backend_sha256=self.backend,
            graphics=self.graphics,phase_index=0,wardrobe_pose='open',count=1,packed_width=1920,packed_height=5,
            footprint=[407,497,125,73],source=self.save('scene.js',source),
            arrays={name:self.save(name+'.bin',value.tobytes()) for name,value in arrays.items()},
            qualification_sha256=_sha(qualification))
        self.path=self.root/'monitor.json';self.write_manifest()

    def save(self,name,raw):
        (self.root/name).write_bytes(raw)
        return {'file':name,'sha256':_sha(raw)}

    def write_manifest(self):
        raw=json.dumps(self.manifest).encode();self.path.write_bytes(raw);self.digest=_sha(raw)

    def load(self,**changes):
        kwargs=dict(expected_scene=self.scene,expected_geometry=self.geometry,expected_backend=self.backend,
            expected_manifest_sha256=self.digest,native_executable=BINARY or '/synthetic/native',
            max_asset_bytes=256*1024*1024,allow_fixture=True)
        runtime=load_monitor_light(self.path,**{**kwargs,**changes})
        self.addCleanup(runtime.close);return runtime

    def state(self,**changes):
        result=copy.deepcopy(self.snapshot)
        for row in result['records']:
            if row['channel'] in changes:row['value']=changes[row['channel']]
        return result

    def make_cycle(self):
        # Synthetic proof packets exercise admission, never numerical validity.
        target=Path(__file__).parents[1]/'scripts/finalize-room-monitor-cycle.py'
        spec=importlib.util.spec_from_file_location('light_cycle_fixture',target)
        cycle=importlib.util.module_from_spec(spec);spec.loader.exec_module(cycle)
        reports=self.root/'phase-reports';reports.mkdir()
        for index in range(320):
            report=dict(schema=1,kind='ambient-room-monitor-light-phase-comparison',phase_index=index,
                baseline_manifest_sha256=self.digest,capture_sha256=_sha(f'original capture {index}'.encode()),
                scene_sha256=self.scene,new_phase_references_passed=True,new_phase_max_display_error=0,
                new_phase_cube_max_display_error=0,new_phase_cube_channels_over_1=0,
                identical_sampling_geometry={name:True for name in cycle.GEOMETRY},
                coefficient_layout_equal=True,changed_coefficient_planes=[],
                phase0_predictions=[dict(id=name,max_display_error=0,channels_over_1=0) for name,_,_ in MONITOR_HELD_OUT],
                phase0_prediction_passed=True,runtime_phase_guard_unchanged=True,
                continuous_cycle_qualified=False,live_acceptance=False)
            (reports/f'phase-{index}.json').write_text(json.dumps(report))
        result=cycle.build_cycle(self.path,self.digest,reports,self.root)
        return Path(result['directory'])/'cycle.json',result['manifest_sha256']

    def test_incomplete_or_unpinned_cycle_refuses_before_native_start(self):
        with patch('room_monitor_light.NativeReferenceBands') as native:
            for changes in ({'cycle_path':self.root/'missing.json'},
                    {'expected_cycle_sha256':'a'*64},
                    {'cycle_path':self.root/'missing.json','expected_cycle_sha256':'a'*64}):
                with self.assertRaises((ValueError,OSError)):self.load(**changes)
            native.assert_not_called()

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native lifecycle')
    def test_complete_cycle_admits_all_phases_but_preserves_context_and_freshness(self):
        path,digest=self.make_cycle()
        with self.load(cycle_path=path,expected_cycle_sha256=digest) as region:
            prepared=region.prepare(self.snapshot,NOW,0)
            for index in range(320):
                self.assertIs(region.prepare(self.snapshot,NOW,index/20),prepared)
            texture=np.zeros((360,640,3),np.uint8)
            for elapsed in (0,.05,4,15.95,16,32.5):
                self.assertEqual(region.render(texture,self.snapshot,NOW,elapsed,prepared=prepared).shape,(48,74,3))
            for state,now,elapsed in ((self.snapshot,NOW+MAX_AGE+1,1),
                    (self.state(**{'panda.presence':'present'}),NOW,1),
                    (self.state(**{'lights.small':'unknown'}),NOW,1),
                    (self.snapshot,NOW,float('nan')),(self.snapshot,NOW,-1)):
                with self.assertRaises(ValueError):region.render(texture,state,now,elapsed,prepared=prepared)

    def test_changed_cycle_phase_refuses_before_native_children_start(self):
        path,digest=self.make_cycle()
        (path.parent/'phase-319.json').write_bytes(b'changed')
        with patch('room_monitor_light.NativeReferenceBands') as native:
            with self.assertRaises(ValueError):self.load(cycle_path=path,expected_cycle_sha256=digest)
            native.assert_not_called()

    def test_source_geometry_backend_manifest_and_fixture_are_exact(self):
        with patch('room_monitor_light.NativeReferenceBands') as native:
            for changes in ({'expected_scene':'a'*64},{'expected_geometry':'b'*64},
                    {'expected_backend':'c'*64},{'expected_manifest_sha256':'d'*64},
                    {'allow_fixture':False},{'max_asset_bytes':1}):
                with self.subTest(changes=changes),self.assertRaises(ValueError):self.load(**changes)
            native.assert_not_called()

    def test_changed_payload_refused_before_any_native_child(self):
        (self.root/'planes.bin').write_bytes(b'changed')
        with patch('room_monitor_light.NativeReferenceBands') as native:
            with self.assertRaises(ValueError):self.load()
            native.assert_not_called()

    def test_malformed_phase_and_footprint_are_not_coerced(self):
        original=copy.deepcopy(self.manifest)
        with patch('room_monitor_light.NativeReferenceBands') as native:
            for changes in ({'phase_index':1},{'phase_index':False},{'footprint':[407,497,125.,73]}):
                self.manifest={**original,**changes};self.write_manifest()
                with self.subTest(changes=changes),self.assertRaises(ValueError):self.load()
            native.assert_not_called()

    def test_missing_changed_or_unsafe_qualification_refused_before_native_start(self):
        path=self.root/'qualification.json';original=path.read_bytes()
        with patch('room_monitor_light.NativeReferenceBands') as native:
            path.unlink()
            with self.assertRaises(ValueError):self.load()
            path.write_bytes(original+b' ')
            with self.assertRaisesRegex(ValueError,'qualification report changed'):self.load()
            path.unlink();saved=self.root/'saved-qualification.json';saved.write_bytes(original)
            path.symlink_to(saved)
            with self.assertRaises(ValueError):self.load()
            native.assert_not_called()

    def test_rehashed_failed_incomplete_or_wrong_case_qualification_is_refused(self):
        variants=[]
        for field,value in (('all_references_passed',False),('scene_sha256','a'*64),
                            ('kind','other'),('held_out',[])):
            variants.append({**copy.deepcopy(self.qualification),field:value})
        for field,value in (('id','another-case'),('mask',True),('color','#000000'),
                ('native_equals_python',False),('channels_over_1',1),
                ('max_display_error',2),('max_display_error',True),('cube_max_display_error',2),
                ('cube_channels_over_1',1),('cube_channels_over_1',True)):
            qa=copy.deepcopy(self.qualification);qa['held_out'][0][field]=value;variants.append(qa)
        qa=copy.deepcopy(self.qualification);qa['held_out'].reverse();variants.append(qa)
        qa=copy.deepcopy(self.qualification);del qa['held_out'][0]['cube_channels_over_1'];variants.append(qa)
        qa=copy.deepcopy(self.qualification);qa['held_out'][1]=copy.deepcopy(qa['held_out'][0]);variants.append(qa)
        with patch('room_monitor_light.NativeReferenceBands') as native:
            for qa in variants:
                raw=json.dumps(qa).encode();(self.root/'qualification.json').write_bytes(raw)
                self.manifest['qualification_sha256']=_sha(raw);self.write_manifest()
                with self.subTest(qualification=qa),self.assertRaises(ValueError):self.load()
            native.assert_not_called()

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native lifecycle')
    def test_prepared_cache_and_content_changes_do_not_prepare_on_frame_path(self):
        with self.load() as region:
            prepared=region.prepare(self.snapshot,NOW,0)
            self.assertIs(region.prepare(self.snapshot,NOW,0),prepared)
            self.assertFalse(prepared.linear.flags.writeable)
            with self.assertRaises(ValueError):prepared.linear.setflags(write=True)
            with patch.object(region,'prepare',side_effect=AssertionError('frame path prepared inline')):
                black=region.render(np.zeros((360,640,3),np.uint8),self.snapshot,NOW,0,prepared=prepared)
                white=region.render(np.full((360,640,3),255,np.uint8),self.snapshot,NOW,0,prepared=prepared)
            self.assertFalse(np.array_equal(black,white));self.assertFalse(white.flags.writeable)
            self.assertEqual(region.stats['preparations'],1)
            children=[region._sum.process,region._native.process,region._projector._native.process]
        self.assertTrue(all(child.returncode==0 for child in children))

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native lifecycle')
    def test_render_cache_uses_exact_pixels_and_owned_generation_not_texture_identity(self):
        path,digest=self.make_cycle()
        with self.load(cycle_path=path,expected_cycle_sha256=digest) as region:
            prepared=region.prepare(self.snapshot,NOW,0)
            black=np.frombuffer(bytes(360*640*3),np.uint8).reshape(360,640,3)
            white=np.frombuffer(bytes([255])*(360*640*3),np.uint8).reshape(360,640,3)
            with patch.object(region._native,'render',wraps=region._native.render) as native:
                first=region.render(black,self.snapshot,NOW,0,prepared=prepared)
                same=np.frombuffer(black.tobytes(),np.uint8).reshape(360,640,3)
                self.assertIs(region.render(same,self.snapshot,NOW,.05,prepared=prepared),first)
                self.assertEqual(native.call_count,1)
                self.assertEqual(region.stats['render_cache_hits'],1)
                changed=region.render(white,self.snapshot,NOW,.10,prepared=prepared)
                self.assertEqual(native.call_count,2)
                self.assertFalse(np.array_equal(first,changed))
                # The ordinary mutable-input path is an independent numerical
                # comparison and must not keep an identity-based cached image.
                expected=region.render(white.copy(),self.snapshot,NOW,.10,prepared=prepared)
                np.testing.assert_array_equal(changed,expected)
                self.assertEqual(native.call_count,3)
                with self.assertRaises(ValueError):changed.setflags(write=True)
                with self.assertRaises(ValueError):
                    region.render(white,self.snapshot,NOW+MAX_AGE+1,.10,prepared=prepared)
                self.assertEqual(native.call_count,3)

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native lifecycle')
    def test_changed_state_expiry_and_phase_never_reuse_stale_preparation(self):
        with self.load() as region:
            prepared=region.prepare(self.snapshot,NOW,0)
            texture=np.frombuffer(bytes(360*640*3),np.uint8).reshape(360,640,3)
            region.render(texture,self.snapshot,NOW,0,prepared=prepared)
            changed=self.state(**{'lights.tall':'on'})
            for state,now,elapsed in ((changed,NOW,0),(self.snapshot,NOW,.05),
                    (self.snapshot,NOW+MAX_AGE+1,0),(self.state(**{'panda.presence':'present'}),NOW,0),
                    (self.state(**{'lights.small':'unknown'}),NOW,0)):
                with self.assertRaises(ValueError):region.render(texture,state,now,elapsed,prepared=prepared)
            with self.assertRaises(ValueError):
                region.render(texture,self.snapshot,NOW,0,prepared=replace(prepared,owner=object()))
            replacement=region.prepare(changed,NOW,0)
            self.assertNotEqual(replacement.weights,prepared.weights)
            self.assertFalse(np.array_equal(region.render(texture,changed,NOW,0,prepared=replacement),
                region.render(texture,self.snapshot,NOW,0,prepared=prepared)))

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native lifecycle')
    def test_failed_preparation_cannot_label_old_response_as_current(self):
        with self.load() as region:
            old=region.prepare(self.snapshot,NOW,0)
            changed=self.state(**{'lights.tall':'on'})
            with patch.object(region._sum,'accumulate',side_effect=RuntimeError('test preparation failure')):
                with self.assertRaises(RuntimeError):region.prepare(changed,NOW,0)
            with self.assertRaises(ValueError):region.render(np.zeros((360,640,3),np.uint8),changed,NOW,0,prepared=old)
            self.assertIs(region._cached,old)

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native lifecycle')
    def test_failed_close_retains_ownership_but_rejects_any_further_render(self):
        region=self.load();prepared=region.prepare(self.snapshot,NOW,0)
        with patch.object(region._native,'close',side_effect=RuntimeError('test close failure')):
            with self.assertRaises(RuntimeError):region.close()
            self.assertFalse(region._closed)
            with self.assertRaises(RuntimeError):region.prepare(self.snapshot,NOW,0)
            with self.assertRaises(RuntimeError):region.render(np.zeros((360,640,3),np.uint8),self.snapshot,NOW,0,prepared=prepared)
        region.close();self.assertEqual(region._native.process.returncode,0)


if __name__=='__main__':unittest.main()
