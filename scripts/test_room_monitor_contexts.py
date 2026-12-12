# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Probe report contracts only; real reference qualification is separate."""
import copy
import importlib.util
import json
from pathlib import Path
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
