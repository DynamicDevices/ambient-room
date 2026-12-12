# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Diagnostic-context checks only; these tests do not qualify more artwork."""
import copy
import importlib.util
from pathlib import Path
import unittest

SPEC=importlib.util.spec_from_file_location('lamp_status_proof',
    Path(__file__).parents[1]/'scripts/check-lamp-status-proof.py')
proof=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proof)
SCENE='a'*64


def manifest():
    rows=[]
    for state in ('off','unknown','unavailable'):
        rows.append(dict(state=state,file='tall-'+state+'.rgba16',bytes=1920*1080*4*2,
            sha256='b'*64,values=[
                dict(channel='lights.'+name,value=state if name=='tall' else 'off')
                for name in ('tall','small','soldering','ceiling')]+[
                dict(channel='cheerlights.color',value='unknown'),
                dict(channel='panda.presence',value='on')]))
    return dict(schema=1,kind='ambient-room-lamp-status-proof',synthetic_fixture=True,
        complete=True,scene_sha256=SCENE,width=1920,height=1080,seconds=1.25,
        exposure=1.05,mask=0,color='unknown',records=rows)


class LampStatusProofTests(unittest.TestCase):
    def test_exact_context(self):
        data=manifest()
        self.assertIs(proof.validate_manifest(data,SCENE),data['records'])

    def test_scene_phase_exposure_and_light_settings(self):
        for field,value in (('schema',2),('scene_sha256','c'*64),('seconds',0),
                ('exposure',1),('mask',1),('color','#ffffff'),('width',1280),
                ('synthetic_fixture',False),('complete',False)):
            with self.subTest(field=field):
                data=manifest();data[field]=value
                with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)
        for digest in ('',None,'not-sha256','A'*64):
            with self.assertRaises(ValueError):proof.validate_manifest(manifest(),digest)

    def test_all_other_values_and_metadata_remain_exact(self):
        for field,value in (('value','off'),('extra','unexpected')):
            data=manifest();data['records'][1]['values'][-1][field]=value
            with self.assertRaisesRegex(ValueError,'only tall-lamp'):
                proof.validate_manifest(data,SCENE)

    def test_record_status_order_and_capture_identity(self):
        data=manifest();data['records'].reverse()
        with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)
        for field,value in (('file','../tall-off.rgba16'),('bytes',10),('sha256','invalid')):
            data=manifest();data['records'][1][field]=value
            with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)

    def test_missing_duplicate_or_wrong_light_values(self):
        data=manifest();data['records'][1]['values'].pop(0)
        with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)
        data=manifest();data['records'][1]['values'].append(copy.deepcopy(data['records'][1]['values'][0]))
        with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)
        for index,value in ((0,'off'),(1,'on'),(4,'#000000')):
            data=manifest();data['records'][1]['values'][index]['value']=value
            with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)

    def test_explicit_interaction_context_and_no_implicit_admission(self):
        data=manifest();data.update(seconds=9.75,mask=14,color='#83c5ff')
        for row in data['records']:
            for value in row['values']:
                if value['channel'] in ('lights.small','lights.soldering','lights.ceiling'):value['value']='on'
                if value['channel']=='cheerlights.color':value['value']='#83c5ff'
        with self.assertRaises(ValueError):proof.validate_manifest(data,SCENE)
        proof.validate_manifest(data,SCENE,seconds=9.75,mask=14,color='#83c5ff')
        for options in (dict(seconds=float('nan')),dict(seconds=16),dict(mask=True),dict(mask=1),dict(mask=15),dict(color='red')):
            with self.assertRaises(ValueError):proof.validate_manifest(manifest(),SCENE,**options)


if __name__=='__main__':unittest.main()
