# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from room_light_response import response_weights
from room_lz4 import compress_block
from room_prepare import LightingRequest,PreparedLighting,LightingSelection
from room_region_motion import LinearRegionMotionResponse
import room_motion_lighting_test as fixtures


class LinearRegionMotionTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.MotionLightingTest(methodName='runTest')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        fixture=self.fixture
        fixture.load()  # Existing independent small fixture/validated files.
        self.args=dict(expected_manifest_sha256=hashlib.sha256((fixture.root/'motion.json').read_bytes()).hexdigest(),
            expected_scene='b'*64,expected_geometry='a'*64,expected_size=(8,4),
            max_asset_bytes=1024*1024,allow_fixture=True,backend='python')
        self.response=self.load()
        self.reference=self.response.detach_lighting_preparation()

    def load(self,**changes):
        return LinearRegionMotionResponse(self.fixture.root/'motion.json',self.fixture.root/'response.json',
            **{**self.args,**changes})

    def selection(self,mask=0,color='#ffffff',*,expiry=20):
        self.reference.render(mask,color)
        request=LightingRequest(1,mask,color,expiry)
        return LightingSelection(PreparedLighting(request,self.reference.snapshot().image,0,self.reference.snapshot()),
            request,True,None)

    def test_absolute_linear_coefficients_and_no_phase_or_state_drift(self):
        for _ in range(3):
            for mask,color in ((0,'#83c5ff'),(1,'#ffffff'),(15,'unknown'),(3,'#000000')):
                selection=self.selection(mask,color)
                actual=self.response.render_selection(selection,26,clock=lambda:1)
                coefficients=self.fixture.fixture.coefficients.astype(np.float64)+self.fixture.changes
                expected=np.einsum('t,thwc->hwc',response_weights(mask,color).astype(np.float64),coefficients,optimize=False)
                np.testing.assert_array_equal(actual,expected.astype(np.float32))
                self.assertEqual(actual.dtype,np.float32)
                with self.assertRaises(ValueError):actual.setflags(write=True)

    def test_explicit_region_and_workspace_admission(self):
        for changes in (dict(allow_fixture=False),dict(expected_size=(211,90)),dict(expected_size=(210,91)),
                        dict(expected_size=(True,4)),dict(expected_size=[8,4])):
            with self.assertRaises(ValueError):self.load(**changes)
        limit=self.load().payload_peak_bytes-1
        with self.assertRaises(ValueError):self.load(max_asset_bytes=limit)

    def test_context_weight_and_snapshot_validation(self):
        selection=self.selection();snapshot=selection.frame.reference
        for changes in (dict(geometry_sha256='e'*64),dict(scene_sha256='e'*64),
                        dict(response_manifest_sha256='e'*64),dict(weights=b'x'),dict(exposure=2),
                        dict(linear=snapshot.linear.copy()),dict(image=snapshot.image.copy())):
            bad=replace(snapshot,**changes)
            with self.assertRaises(ValueError):self.response.render(0,'#ffffff',26,prepared=bad)
        with self.assertRaises(ValueError):self.response.render(1,'#ffffff',26,prepared=snapshot)
        with self.assertRaises(ValueError):self.response.render(0,'#ffffff',26)
        with self.assertRaises(ValueError):self.load().render(0,'#ffffff',26,prepared=snapshot)
        for index in (True,0,320):
            with self.assertRaises(ValueError):self.response.render_selection(selection,index,clock=lambda:1)

    def test_freshness_before_and_after_composition(self):
        selection=self.selection()
        for bad in (replace(selection,failure='failed'),replace(selection,current=False),
                    replace(selection,frame=None),replace(selection,requested=None)):
            with self.assertRaises(ValueError):self.response.render_selection(bad,26,clock=lambda:1)
        with self.assertRaises(ValueError):self.response.render_selection(selection,26,clock=lambda:20)
        ticks=iter([1,20])
        with self.assertRaises(ValueError):self.response.render_selection(selection,26,clock=lambda:next(ticks))

    def test_prior_output_and_reference_survive_later_changes_and_failure(self):
        selection=self.selection()
        first=self.response.render_selection(selection,26,clock=lambda:1)
        saved=first.copy();reference=selection.frame.reference.linear.copy()
        self.reference.render(15,'unknown')
        np.testing.assert_array_equal(selection.frame.reference.linear,reference)
        np.testing.assert_array_equal(self.response.render_selection(selection,26,clock=lambda:1),saved)
        path=self.fixture.root/'phase-26.lz4';path.write_bytes(path.read_bytes()+b'x')
        with self.assertRaises(ValueError):self.response.render_selection(selection,26,clock=lambda:1)
        np.testing.assert_array_equal(first,saved)

    def test_nonfinite_negative_overflow_and_corrupt_payload_rejected(self):
        for value in (np.nan,-10,70000):
            block=self.fixture.phase['blocks'][0].copy()
            raw=np.full((1,1,3),value,dtype='<f8').tobytes();encoded=compress_block(raw)
            block.update(offset=0,raw_bytes=len(raw),compressed_bytes=len(encoded),sha256=hashlib.sha256(encoded).hexdigest())
            self.fixture.phase['blocks']=[block];self.fixture.phase['payload_bytes']=len(encoded)
            (self.fixture.root/'phase-26.lz4').write_bytes(encoded)
            self.fixture.load();self.args['expected_manifest_sha256']=hashlib.sha256((self.fixture.root/'motion.json').read_bytes()).hexdigest()
            self.response=self.load();self.reference=self.response.detach_lighting_preparation()
            with self.assertRaises(ValueError):self.response.render_selection(self.selection(),26,clock=lambda:1)

    def test_corrupt_later_active_block_cannot_mutate_previous_output(self):
        first=self.response.render_selection(self.selection(),26,clock=lambda:1)
        expected=first.copy()
        path=self.fixture.root/'phase-26.lz4';raw=bytearray(path.read_bytes())
        raw[self.fixture.phase['blocks'][1]['offset']]^=1;path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError,'digest'):
            self.response.render_selection(self.selection(1),26,clock=lambda:1)
        np.testing.assert_array_equal(first,expected)


if __name__=='__main__':unittest.main()
