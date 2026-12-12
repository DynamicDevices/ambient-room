# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import sys
from pathlib import Path
import unittest
from types import SimpleNamespace

import numpy as np

sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_status_cube import CubeStatusRenderer,CubeStatusProjector,CubeLightingBackground

SCENE='a'*64
GEOMETRY='b'*64


class CubeStatusTests(unittest.TestCase):
    def setUp(self):
        self.unknown=np.zeros((90,210,4),np.float32)
        self.unknown[5:9,10:20]=[.2,.3,.4,1]
        self.unavailable=self.unknown.copy();self.unavailable[5:9,10:20,0]=.8
        self.background=np.ones((90,210,3),np.float32)*.7
        self.args=dict(scene_sha256=SCENE,geometry_sha256=GEOMETRY)
        self.renderer=CubeStatusRenderer(self.unknown,self.unavailable,**self.args,allow_fixture=True)

    def compose(self,state,**kwargs):
        return self.renderer.compose(self.background,state,**self.args,mask=0,**kwargs)

    def test_explicit_fixture_only(self):
        with self.assertRaises(ValueError):CubeStatusRenderer(self.unknown,self.unavailable,**self.args)

    def test_independent_states_and_removal_against_current_background(self):
        for state,layer in (('unknown',self.unknown),('unavailable',self.unavailable)):
            result=self.compose(state)
            self.assertTrue(np.array_equal(result[5:9,10:20],layer[5:9,10:20,:3].astype(np.float16)))
            self.assertTrue(np.array_equal(result[0,0],self.background[0,0].astype(np.float16)))
        self.background[:]=3
        self.assertTrue(np.array_equal(self.compose('off'),self.background.astype(np.float16)))
        self.assertTrue(np.all(self.compose('unknown')[0,0]==3))

    def test_owned_immutable_layers_and_results(self):
        first=self.compose('unknown');self.unknown[:]=0;self.background[:]=4
        self.assertTrue(np.any(self.compose('unknown')[5:9,10:20]!=4))
        self.assertEqual(float(first[0,0,0]),float(np.float16(.7)))
        with self.assertRaises(ValueError):first[0,0,0]=0

    def test_rejects_context_mask_and_invalid_background(self):
        for args in (dict(scene_sha256='c'*64,geometry_sha256=GEOMETRY,mask=0),
                     dict(scene_sha256=SCENE,geometry_sha256='c'*64,mask=0),
                     dict(**self.args,mask=1),dict(**self.args,mask=True)):
            with self.assertRaises(ValueError):self.renderer.compose(self.background,'unknown',**args)
        self.background[0,0,0]=np.nan
        with self.assertRaises(ValueError):self.compose('off')

    def test_partial_alpha_or_transparent_colour_not_admitted(self):
        for pixel in ([.1,.2,.3,.5],[1,0,0,0]):
            layer=self.unknown.copy();layer[0,0]=pixel
            with self.assertRaises(ValueError):CubeStatusRenderer(layer,self.unavailable,**self.args,allow_fixture=True)


class CubeStatusProjectionTests(unittest.TestCase):
    def setUp(self):
        self.weights=np.empty((33,106,4),np.float32);self.weights[:]=[.1,.2,.3,.4]
        self.args=dict(scene_sha256=SCENE,backend_sha256=GEOMETRY)
        self.projector=CubeStatusProjector(self.weights,**self.args,allow_fixture=True,backend='python')
        y,x=np.indices((90,210));self.cube=np.zeros((90,210,3),np.float32)
        self.cube[:,:,0]=(x%2==0)&(y%2==0)
        self.cube[:,:,1]=(x%2==1)&(y%2==0)
        self.cube[:,:,2]=(x%2==0)&(y%2==1)

    def test_one_hot_parity_grid_reproduces_measured_channels(self):
        output=self.projector.project(self.cube,**self.args)
        np.testing.assert_array_equal(output,self.weights[:,:,:3])

    def test_owned_weights_and_immutable_independent_result(self):
        first=self.projector.project(self.cube,**self.args)
        expected=self.projector.project(np.full_like(self.cube,2),**self.args)
        self.weights[:]=0;self.cube[:]=2
        np.testing.assert_array_equal(self.projector.project(self.cube,**self.args),expected)
        np.testing.assert_allclose(first[0,0],[.1,.2,.3])
        with self.assertRaises(ValueError):first[0,0]=0

    def test_explicit_admission_and_normalization(self):
        with self.assertRaises(ValueError):CubeStatusProjector(self.weights,**self.args)
        for value in (np.nan,-1,2):
            weights=self.weights.copy();weights[0,0,0]=value
            with self.assertRaises(ValueError):CubeStatusProjector(weights,**self.args,allow_fixture=True)
        with self.assertRaises(ValueError):CubeStatusProjector(self.weights.astype(np.float16),**self.args,allow_fixture=True)

    def test_source_backend_and_input_rejection(self):
        for args in (dict(scene_sha256='c'*64,backend_sha256=GEOMETRY),
                     dict(scene_sha256=SCENE,backend_sha256='c'*64)):
            with self.assertRaises(ValueError):self.projector.project(self.cube,**args)
        self.cube[0,0]=np.inf
        with self.assertRaises(ValueError):self.projector.project(self.cube,**self.args)


class CubeLightingBackgroundTests(unittest.TestCase):
    def setUp(self):
        self.coefficients=np.zeros((28,90,210,3),np.float32)
        self.coefficients[0]=2;self.coefficients[1]=.25
        self.coefficients[23]=.5;self.coefficients[24]=.125
        self.decoded=[]
        def decode(row):self.decoded.append(row);return self.coefficients
        self.response=SimpleNamespace(kind='ambient-room-frozen-pose-light-response',width=210,height=90,
            scene_sha256=SCENE,geometry_sha256=GEOMETRY,seconds=1.25,
            strips=[dict(y=0,height=90)],_decode=decode)
        self.background=CubeLightingBackground(self.response,allow_fixture=True)
        self.args=dict(scene_sha256=SCENE,geometry_sha256=GEOMETRY,seconds=1.25)

    def test_known_and_unknown_response_branches(self):
        np.testing.assert_array_equal(self.background.prepare(1,'#ffffff',**self.args),np.float16(2.25))
        np.testing.assert_array_equal(self.background.prepare(1,'unknown',**self.args),np.float16(.625))

    def test_diagnostic_admission_and_context_before_decode(self):
        with self.assertRaises(ValueError):CubeLightingBackground(self.response)
        for field,value in (('seconds',9.75),('geometry_sha256','c'*64),('scene_sha256','c'*64)):
            args={**self.args,field:value}
            with self.assertRaises(ValueError):self.background.prepare(0,'unknown',**args)
        with self.assertRaises(ValueError):self.background.prepare(True,'unknown',**self.args)
        self.assertEqual(self.decoded,[])

    def test_output_independent_of_later_strip_changes_and_immutable(self):
        first=self.background.prepare(0,'unknown',**self.args)
        self.coefficients[23]=7
        np.testing.assert_array_equal(self.background.prepare(0,'unknown',**self.args),np.float16(7))
        np.testing.assert_array_equal(first,np.float16(.5))
        with self.assertRaises(ValueError):first[0,0]=0

    def test_negative_light_and_half_overflow_rejected(self):
        for value in (-1,65505):
            self.coefficients[23]=value
            with self.assertRaises(ValueError):self.background.prepare(0,'unknown',**self.args)


if __name__=='__main__':unittest.main()
