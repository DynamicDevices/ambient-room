# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
spec=importlib.util.spec_from_file_location('monitor_lights',Path(__file__).with_name('check-room-monitor-light-response.py'))
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


class MonitorLightResponseTests(unittest.TestCase):
    def test_partial_export_binds_derivation_and_resume_refuses_changed_sidecar(self):
        # Real exporter and saved manifest; browser radiance is synthetic.
        with tempfile.TemporaryDirectory() as temporary:
            parent=Path(temporary);prepared=parent/'prepared';prepared.mkdir()
            rgba=bytes(640*360*4)
            for name,data in (('room3d.bundle.js',b'scene'),('room-player-display.js',b'player'),
                              ('player-original.rgba8',rgba)):
                (prepared/name).write_bytes(data)
            original=dict(kind='ambient-room-monitor-sampling-experiment',synthetic_fixture=True,complete=True,
                artwork_origin='original-source-prepared-bytes',mip_mode='canonical',values=[],
                scene_sha256=checker._sha(b'scene'),player_source_sha256=checker._sha(b'player'),
                records=[dict(kind='player',original_rgba_file='player-original.rgba8',original_rgba_sha256=checker._sha(rgba))])
            (prepared/'sampling.json').write_text(json.dumps(original))
            code=r'''
import {mock} from 'node:test';
const [prepared,parent,exporter,offline,...resume]=process.argv.slice(2);
const raw=Buffer.alloc(48*74*16);
for(let offset=0;offset<raw.length;offset+=16){
  [.125,.25,.5,1].forEach((value,i)=>raw.writeFloatLE(value,offset+4*i));
}
mock.module(offline,{namedExports:{withOfflineRoomCapture:async work=>{
  console.log('test-browser-started');return work({
  sceneSha256:'%s',captureSha256:'c'.repeat(64),graphics:{renderer:'synthetic'},
  captureMonitorCube:async()=>({bytes:Buffer.alloc(1024*1024*8)}),
  capturePreparedMonitor:async()=>{throw new Error('test must yield before heldouts');},
  captureMonitorTransfer:async()=>({synthetic:true}),captureMonitorWeights:async()=>raw
});}}});
let reads=0;mock.method(performance,'now',()=>reads++ ? 110001 : 0);
process.argv=[process.execPath,exporter,prepared,parent,...resume];
await import(exporter);
''' % checker._sha(b'scene')
            driver=parent/'capture-driver.mjs';driver.write_text(code)
            command=['node','--experimental-test-module-mocks',str(driver),
                str(prepared),str(parent),Path(__file__).with_name('export-room-monitor-light-response.mjs').resolve().as_uri(),
                Path(__file__).with_name('offline-room-capture.mjs').resolve().as_uri()]
            completed=subprocess.run(command,capture_output=True,text=True,timeout=20)
            self.assertEqual(completed.returncode,0,completed.stderr[-2048:])
            result=json.loads(completed.stdout.splitlines()[-1]);self.assertEqual(result['rows'],1)
            root=Path(result['root']);manifest=json.loads((root/'capture.partial.json').read_text())
            self.assertEqual(len(manifest['rows']),1)
            self.assertEqual(checker.projection_derivation(root,manifest),
                (root/'projection.weights32').read_bytes())
            resumed=subprocess.run(command+[str(root)],capture_output=True,text=True,timeout=20,check=True)
            self.assertEqual(json.loads(resumed.stdout.splitlines()[-1])['rows'],1)
            path=root/'projection-original.weights32';original_bytes=path.read_bytes()
            for kind in ('missing','changed'):
                if kind=='missing':path.unlink()
                else:path.write_bytes(b'!'+original_bytes[1:])
                refused=subprocess.run(command+[str(root)],capture_output=True,text=True,timeout=20)
                self.assertNotEqual(refused.returncode,0,kind)
                self.assertNotIn('test-browser-started',refused.stdout,kind)
                path.write_bytes(original_bytes)
            path=root/'projection-origin.json';raw=path.read_bytes();changed=bytearray(raw);changed[0]^=1;path.write_bytes(changed)
            refused=subprocess.run(command+[str(root)],capture_output=True,text=True,timeout=20)
            self.assertNotEqual(refused.returncode,0)
            self.assertIn('Committed capture payload changed',refused.stderr)

    def test_spherical_zero_does_not_hide_failed_cube_reference(self):
        passed=dict(max_display_error=0,channels_over_1=0,cube_max_display_error=1,
            cube_channels_over_1=0,native_equals_python=True)
        self.assertTrue(checker.reference_passed(passed))
        for changes in ({'cube_max_display_error':2},{'cube_channels_over_1':1},
                {'cube_max_display_error':True},{'cube_channels_over_1':True}):
            self.assertFalse(checker.reference_passed({**passed,**changes}))
        del passed['cube_channels_over_1']
        self.assertFalse(checker.reference_passed(passed))

    def test_projection_derivation_binds_original_corrected_method_source_and_phase(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            def save(name,raw):
                (root/name).write_bytes(raw)
                return dict(file=name,bytes=len(raw),sha256=checker._sha(raw))
            for opaque in (True,False):
                weights=np.full((48,74,4),.25,dtype='<f4')
                if opaque:weights[:,:,3]=1
                corrected=weights.copy();corrected[:,:,3]=.25
                manifest=dict(scene_sha256='a'*64,capture_sha256='b'*64,seconds=4,
                    projection=save('projection.weights32',corrected.tobytes()))
                origin=dict(method='bilinear-partition-of-unity-fourth-weight' if opaque else 'four-measured-channels',
                    original=save('projection-original.weights32',weights.tobytes()),
                    corrected_sha256=manifest['projection']['sha256'],
                    **{key:manifest[key] for key in ('scene_sha256','capture_sha256','seconds')})
                sidecar=json.dumps(origin).encode()
                manifest['projection_origin']=save('projection-origin.json',sidecar)
                self.assertEqual(checker.projection_derivation(root,manifest),corrected.tobytes())
                # Changed bytes fail even before semantic validation.
                (root/'projection-origin.json').write_bytes(sidecar+b' ')
                with self.assertRaises(ValueError):checker.projection_derivation(root,manifest)
                # Rehashing a changed sidecar cannot mask an invalid derivation.
                for changes in ({'method':'unverified'}, {'scene_sha256':'c'*64},
                        {'capture_sha256':'c'*64},{'seconds':0},{'seconds':True},
                        {'corrected_sha256':'c'*64}):
                    invalid=copy.deepcopy(origin);invalid.update(changes)
                    manifest['projection_origin']=save('projection-origin.json',json.dumps(invalid).encode())
                    with self.subTest(opaque=opaque,changes=changes),self.assertRaises(ValueError):
                        checker.projection_derivation(root,manifest)
                manifest['projection_origin']=save('projection-origin.json',sidecar)
                altered=weights.copy();altered[0,0,0]=.5
                (root/'projection-original.weights32').write_bytes(altered.tobytes())
                with self.assertRaises(ValueError):checker.projection_derivation(root,manifest)
                origin['original']=save('projection-original.weights32',altered.tobytes())
                manifest['projection_origin']=save('projection-origin.json',json.dumps(origin).encode())
                with self.assertRaises(ValueError):checker.projection_derivation(root,manifest)

    def test_bad_phase_is_rejected_before_source_reads(self):
        for phase in (-1,320,True,1.5,None):
            with self.subTest(phase=phase),self.assertRaisesRegex(ValueError,'exact20Hz phase'):
                checker.check('/nonexistent','/synthetic/native',expected_phase_index=phase)

    def test_nonzero_capture_requires_its_explicit_phase_not_default_admission(self):
        fields=('schema kind synthetic_fixture complete scene_sha256 capture_sha256 graphics seconds values '
            'source_owned_rgba player_source_sha256 uv lod projection projection_origin transfer rows artwork_scope '
            'continuous_cycle_qualified native_qualified live_acceptance credit recovered_partial_capture rechecked_shared_probes').split()
        manifest=dict.fromkeys(fields)
        manifest.update(schema=1,kind='ambient-room-monitor-light-response-capture',synthetic_fixture=True,
            complete=True,recovered_partial_capture=False,rechecked_shared_probes=False,
            seconds=6,scene_sha256='a'*64,player_source_sha256='a'*64,rows=[])
        with tempfile.TemporaryDirectory() as temporary,patch.object(checker,'source_digest',return_value='a'*64):
            root=Path(temporary);(root/'capture.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'exact source-owned baseline'):
                checker.check(root,'/synthetic/native')
            # Explicit phase only reaches the remaining full qualification;
            # an empty/partial cycle is still not an accepted asset.
            with self.assertRaisesRegex(ValueError,'all28 basis'):
                checker.check(root,'/synthetic/native',expected_phase_index=120)

    def test_exact_basis_and_heldout_case_contract(self):
        from room_monitor_light import MONITOR_HELD_OUT
        rows=checker.sample_contract()
        self.assertEqual(len(rows),40)
        self.assertEqual(sum(row[3] for row in rows),28)
        self.assertEqual(len({row[0] for row in rows}),40)
        self.assertEqual([row[1] for row in rows[-4:]],[15,5,10,3])
        self.assertTrue(all(row[2]=='unknown' for row in rows[-4:]))
        self.assertEqual(tuple(row[:3] for row in rows if not row[3]),MONITOR_HELD_OUT)
        self.assertNotEqual({(row[1],row[2]) for row in rows[:28]},
                            {(row[1],row[2]) for row in rows[28:]})

    def samples(self,pixels):
        return {name:np.full((1,pixels,3),.25+index*.001,np.float32)
                for index,(name,_,_,basis) in enumerate(checker.sample_contract()) if basis}

    def test_packing_preserves_coefficients_and_zero_pads_native_band(self):
        samples=self.samples(1921)
        expected=checker.compile_response(samples)
        planes=checker.packed_planes(samples)
        self.assertEqual(planes.shape,(28,2,1920,3))
        np.testing.assert_array_equal(planes.reshape(28,-1,3)[:,:1921],expected.reshape(28,-1,3))
        self.assertTrue(np.all(planes.reshape(28,-1,3)[:,1921:]==0))
        with self.assertRaises(ValueError):checker.packed_planes(self.samples(1920*32+1))

    def test_asset_digest_and_explicit_size_are_checked(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'asset').write_bytes(b'abc')
            row=dict(file='asset',bytes=3,sha256=checker._sha(b'abc'))
            self.assertEqual(checker.file_bytes(root,row,3),b'abc')
            for changes in ({'file':'../asset'},{'bytes':4},{'sha256':'f'*64}):
                with self.assertRaises(ValueError):checker.file_bytes(root,{**row,**changes},3)

    def test_incomplete_capture_is_not_a_qualified_response(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'capture.json').write_text(json.dumps({'complete':False}))
            with self.assertRaises(ValueError):checker.check(root,'/synthetic/native')

    def test_recovery_requires_explicit_shared_probe_recheck(self):
        fields=('schema kind synthetic_fixture complete scene_sha256 capture_sha256 graphics seconds values '
            'source_owned_rgba player_source_sha256 uv lod projection projection_origin transfer rows artwork_scope '
            'continuous_cycle_qualified native_qualified live_acceptance credit recovered_partial_capture rechecked_shared_probes').split()
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for recovered,rechecked in ((True,False),(1,True),('true',True),(False,0)):
                manifest=dict.fromkeys(fields)
                manifest.update(recovered_partial_capture=recovered,rechecked_shared_probes=rechecked)
                (root/'capture.json').write_text(json.dumps(manifest))
                with self.subTest(recovered=recovered,rechecked=rechecked),self.assertRaisesRegex(ValueError,'shared-probe recheck'):
                    checker.check(root,'/synthetic/native')

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native accumulator')
    def test_native_response_evaluation_matches_independent_double_sum(self):
        planes=checker.packed_planes(self.samples(1921))
        with checker.NativeReferenceBands(BINARY,1.05) as native:
            for mask,color in ((0,'#000000'),(15,'#83c5ff'),(5,'unknown')):
                weights=checker.response_weights(mask,color);active=np.flatnonzero(weights)
                actual=native.accumulate(np.zeros(planes.shape[1:],np.float64),len(active),
                    ((0,0,float(weights[index]),planes[index]) for index in active))
                np.testing.assert_array_equal(actual,checker.reference_sum(planes,weights))
        self.assertEqual(native.process.returncode,0)


if __name__=='__main__':unittest.main()
