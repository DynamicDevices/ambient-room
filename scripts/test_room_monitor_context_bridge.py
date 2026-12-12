# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Small synthetic comparisons; not full-scene or runtime acceptance."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

spec=importlib.util.spec_from_file_location('monitor_bridge',Path(__file__).with_name('check-room-monitor-context-bridge.py'))
bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)


class MonitorContextBridgeTests(unittest.TestCase):
    def test_strip_measures_inside_outside_and_absolute_bounds(self):
        before=np.full((4,8,3),.25,np.float32);after=before.copy()
        after[1,3]=.75;after[3,7]=.5
        result=bridge.compare_strip(before,after,10,(2,10,3,3))
        self.assertEqual(result['linear_changed_pixels'],2)
        self.assertEqual(result['outside_linear_changed_pixels'],1)
        self.assertEqual(result['display_changed_pixels'],2)
        self.assertEqual(result['outside_display_changed_pixels'],1)
        self.assertEqual(result['linear_change_bounds'],[3,11,5,3])
        self.assertGreater(result['max_display_change'],0)

    def test_identical_and_sub_display_changes_remain_distinct(self):
        before=np.full((2,2,3),.25,np.float32)
        same=bridge.compare_strip(before,before,0,(0,0,1,1))
        self.assertEqual(same['linear_changed_pixels'],0);self.assertIsNone(same['linear_change_bounds'])
        after=before.copy();after[1,1,0]=np.nextafter(after[1,1,0],np.float32(1))
        result=bridge.compare_strip(before,after,0,(0,0,1,1))
        self.assertEqual(result['outside_linear_changed_pixels'],1)
        self.assertEqual(result['display_changed_pixels'],0)

    def test_invalid_strip_and_boolean_coordinates_rejected(self):
        before=np.zeros((2,2,3),np.float32)
        for after in (np.zeros((1,2,3),np.float32),before.astype(np.float64),before+np.nan,before-1):
            with self.subTest(after=after.shape),self.assertRaises(ValueError):
                bridge.compare_strip(before,after,0)
        with self.assertRaises(ValueError):bridge.compare_strip(before,before,True)
        with self.assertRaises(ValueError):bridge.compare_strip(before,before,0,(True,0,1,1))

    def context(self,preset):
        values=[dict(channel=channel,value='unknown') for channel in bridge.VALUES]
        for row in values:
            if row['channel']=='monitors.soldering':row['value']=preset
        return dict(schema=1,kind='synthetic metadata',synthetic_fixture=True,complete=True,case='pets',
            scene_sha256='a'*64,graphics={'renderer':'synthetic'},width=1920,height=1080,
            exposure=1.05,strip_rows=32,seconds=0,active=values,
            rows=[dict(id=str(index),basis=index<28,mask=0,color='unknown',values=copy.deepcopy(values)) for index in range(40)])

    def test_only_exact_selected_preset_may_change(self):
        before=self.context('printing');after=self.context('music')
        bridge.validate_pair(before,after)
        variants=[]
        for key,value in (('seconds',.05),('scene_sha256','b'*64),('graphics',{'renderer':'another'})):
            variants.append({**copy.deepcopy(after),key:value})
        changed=copy.deepcopy(after);changed['rows'][7]['values'][0]['value']='on';variants.append(changed)
        changed=copy.deepcopy(after);changed['rows'][0]['values'].pop();variants.append(changed)
        changed=copy.deepcopy(after);changed['active'][0]=copy.deepcopy(changed['active'][1]);variants.append(changed)
        changed=copy.deepcopy(after);changed['rows'][0]['id']='different';variants.append(changed)
        changed=copy.deepcopy(after)
        for row in changed['active']:
            if row['channel']=='monitors.soldering':row['value']='off'
        variants.append(changed)
        for changed in variants:
            with self.subTest(changed=changed.keys()),self.assertRaises(ValueError):bridge.validate_pair(before,changed)
        with self.assertRaises(ValueError):bridge.validate_pair({**before,'exposure':2},{**after,'exposure':2})

    def test_metadata_change_is_refused_before_any_report_is_written(self):
        before=self.context('printing');after=self.context('music')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);left=root/'printing';right=root/'music';left.mkdir();right.mkdir()
            raw=json.dumps(before).encode();(left/'capture.json').write_bytes(raw)
            (right/'capture.json').write_text(json.dumps(after));output=root/'report.json'
            samples={row['id']:np.zeros((1,1,3),np.float32) for row in before['rows']}
            def changed(*args):
                (left/'capture.json').write_bytes(raw+b' ')
                return samples
            with patch.object(bridge.reader,'read_capture',side_effect=((before,[]),(after,[]))), \
                 patch.object(bridge.reader,'capture_strip',side_effect=changed):
                with self.assertRaisesRegex(ValueError,'metadata changed during comparison'):
                    bridge.compare(left,right,root/'source.js',output)
            self.assertFalse(output.exists())


if __name__=='__main__':unittest.main()
