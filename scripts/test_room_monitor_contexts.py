# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Probe report contracts only; real reference qualification is separate."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
spec=importlib.util.spec_from_file_location('monitor_contexts',Path(__file__).with_name('check-room-monitor-contexts.py'))
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)


class MonitorContextTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name);self.source='a'*64
        self.rows=[]
        lights=('lights.tall','lights.small','lights.soldering','lights.ceiling')
        for index,(seconds,mask) in enumerate(((0,0),(6,0),(9,15),(11.5,15))):
            path=self.root/str(index);path.mkdir()
            captured={'scene_sha256':self.source,'seconds':seconds,'values':[
                {'channel':channel,'value':'on' if mask&(1<<bit) else 'off'}
                for bit,channel in enumerate(lights)]+[{'channel':'monitors.soldering','value':'music'}]}
            raw=json.dumps(captured).encode();(path/'sampling.json').write_bytes(raw)
            self.rows.append(dict(directory=str(path),seconds=seconds,mask=mask,manifest_sha256=checker._sha(raw)))
        self.manifest=dict(schema=1,kind='ambient-room-monitor-context-probe',synthetic_fixture=True,
            complete=True,scene_sha256=self.source,directories=self.rows,native_qualified=False,live_acceptance=False)
        self.save()
        self.arrays={key:np.zeros(1,dtype=dtype).tobytes() for key,dtype in
            [('u','<f4'),('v','<f4'),('lod','<f4'),('base','<f4'),('coefficient','<f4'),
             ('transfer','<f8'),('x','<i4'),('y','<i4'),('projection','<f4')]}
        self.arrays['black_cube']=np.zeros((1024,1024,3),'<f2').tobytes()

    def save(self): (self.root/'contexts.json').write_text(json.dumps(self.manifest))

    def measured(self,*_,**__):
        return {'_assets':copy.copy(self.arrays),'cube_footprint':[0,0,1,1]}

    def test_exported_forced_alpha_contexts_pass_real_projection_admission(self):
        # Only browser capture and unrelated reference probes are synthetic.
        # Exercise the actual exporter, context checker and projection guard.
        prepared=self.root/'prepared';prepared.mkdir()
        source=b'frozen synthetic bundle';rgba=bytes(640*360*4);png=b'synthetic texture'
        for name,data in [('room3d.bundle.js',source),('room-player-display.js',b'player'),
                          ('player-original.rgba8',rgba),('player-texture.png',png)]:
            (prepared/name).write_bytes(data)
        original=dict(kind='ambient-room-monitor-sampling-experiment',complete=True,
            synthetic_fixture=True,artwork_origin='original-source-prepared-bytes',mip_mode='canonical',
            scene_sha256=checker._sha(source),player_source_sha256=checker._sha(b'player'),
            values=json.loads((self.root/'0'/'sampling.json').read_text())['values'],
            records=[dict(kind='player',original_rgba_file='player-original.rgba8',
                original_rgba_sha256=checker._sha(rgba),texture_sha256=checker._sha(png))])
        (prepared/'sampling.json').write_text(json.dumps(original))
        script=r'''
import {mock} from 'node:test';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
const [input,parent,exporter,offline]=process.argv.slice(1);
const sha=b=>createHash('sha256').update(b).digest('hex');
const scene=await readFile(input+'/room3d.bundle.js');
const raw=Buffer.alloc(48*74*16);
for(let offset=0;offset<raw.length;offset+=16){
  [.125,.25,.5,1].forEach((value,i)=>raw.writeFloatLE(value,offset+4*i));
}
mock.module(offline,{namedExports:{withOfflineRoomCapture:async work=>work({
  sceneSha256:sha(scene),captureSha256:'c'.repeat(64),graphics:{renderer:'synthetic'},
  capture:async()=>Buffer.from('restored'),
  captureMonitorCube:async()=>({bytes:Buffer.alloc(4)}),
  capturePreparedMonitor:async()=>Buffer.alloc(4),
  captureMonitorTransfer:async()=>({synthetic:true}),captureMonitorWeights:async()=>raw
})}});
process.argv=[process.execPath,exporter,input,parent];
await import(exporter);
'''
        completed=subprocess.run(['node','--experimental-test-module-mocks','--input-type=module',
            '--eval',script,str(prepared),str(self.root),
            Path(__file__).with_name('export-room-monitor-contexts.mjs').resolve().as_uri(),
            Path(__file__).with_name('offline-room-capture.mjs').resolve().as_uri()],
            capture_output=True,text=True,timeout=20,check=True)
        root=Path(json.loads(completed.stdout.splitlines()[-1])['root'])
        manifest=json.loads((root/'contexts.json').read_text())
        self.assertEqual(len(manifest['directories']),4)
        calls=[]
        def projection_reference(path,**kwargs):
            sampling=json.loads((path/'sampling.json').read_text());plan=sampling['projection']
            raw=(path/'projection-original.weights32').read_bytes()
            actual=(path/'projection.weights32').read_bytes()
            self.assertEqual(checker._sha(raw),plan['derivation']['original_sha256'])
            self.assertEqual(checker._sha(actual),plan['sha256'])
            self.assertEqual(plan['derivation']['method'],'bilinear-partition-of-unity-fourth-weight')
            binding=dict(scene_sha256=sampling['scene_sha256'],backend_sha256='b'*64,
                         allow_fixture=True,backend='python')
            weights=lambda data:np.frombuffer(data,'<f4').reshape(48,74,4)
            np.testing.assert_array_equal(weights(actual)[:,:,:3],weights(raw)[:,:,:3])
            with self.assertRaises(ValueError):checker.reference.MonitorProjector(weights(raw),**binding)
            with checker.reference.MonitorProjector(weights(actual),**binding):pass
            calls.append(path)
            return self.measured()
        with patch.object(checker.reference,'check',side_effect=projection_reference):
            result=checker.check(root,'/synthetic/native')
        self.assertEqual(len(calls),4)
        self.assertTrue(result['all_references_passed'])
        self.assertFalse(result['continuous_cycle_qualified'])
        self.assertFalse(result['live_acceptance'])

    def test_numeric_comparison_and_shape_mismatch(self):
        first=np.array([0,2],'<f4').tobytes();second=np.array([0,3],'<f4').tobytes()
        self.assertEqual(checker.difference(first,second,'<f4'),
            dict(same=False,aligned=True,different_values=1,max_abs_error=1.))
        self.assertEqual(checker.difference(first,second[:4],'<f4'),dict(same=False,aligned=False))

    def test_no_production_claim_even_if_every_measured_component_matches(self):
        with patch.object(checker.reference,'check',side_effect=self.measured):
            result=checker.check(self.root,'/synthetic/native')
        self.assertTrue(result['all_references_passed'])
        self.assertTrue(all(result['same_across_cases'].values()))
        self.assertFalse(result['continuous_cycle_qualified'])
        self.assertFalse(result['parameterised_renderer_qualified'])
        self.assertFalse(result['live_acceptance'])

    def test_one_failed_reference_prevents_invariance_claims(self):
        calls=0
        def partial(*args,**kwargs):
            nonlocal calls
            calls+=1
            if calls==2:raise ValueError('reference failed')
            return self.measured()
        with patch.object(checker.reference,'check',side_effect=partial):
            result=checker.check(self.root,'/synthetic/native')
        self.assertFalse(result['all_references_passed'])
        self.assertFalse(any(result['same_across_cases'].values()))
        self.assertFalse(result['contexts'][1]['reference_passed'])

    def test_changed_manifest_rejected_before_native_reference(self):
        (self.root/'0'/'sampling.json').write_text('{}')
        with patch.object(checker.reference,'check') as native:
            with self.assertRaises(ValueError):checker.check(self.root,'/synthetic/native')
            native.assert_not_called()

    def test_source_phase_and_mask_cannot_be_relabelled(self):
        original=json.loads((self.root/'0'/'sampling.json').read_bytes())
        for field in ('source','phase','mask'):
            captured=copy.deepcopy(original)
            if field=='source':captured['scene_sha256']='b'*64
            elif field=='phase':captured['seconds']=.05
            else:captured['values'][0]['value']='on'
            raw=json.dumps(captured).encode()
            (self.root/'0'/'sampling.json').write_bytes(raw)
            self.rows[0]['manifest_sha256']=checker._sha(raw);self.save()
            with self.subTest(field=field),patch.object(checker.reference,'check') as native:
                with self.assertRaises(ValueError):checker.check(self.root,'/synthetic/native')
                native.assert_not_called()


if __name__=='__main__':unittest.main()
