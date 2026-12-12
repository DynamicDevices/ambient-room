# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Diagnostic stage contracts; fake pixels do not qualify native/guest output."""
import copy
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_compositor import display_rgb
from room_light_response import response_key
from room_motion_renderer import MotionFrameRenderer
from room_prepare import LightingSelection,PreparedLighting
from room_status_motion_renderer import TallLampStatusMotionRenderer
from test_room_motion_renderer import NOW,SCENE,Preparer,observation

BACKEND='b'*64


class StablePreparer(Preparer):
    def __init__(self):super().__init__();self.frame=None;self.key=None
    def request(self,mask,color,*,valid_until):
        version=super().request(mask,color,valid_until=valid_until)
        if self.key!=(mask,color.lower()):
            self.key=(mask,color.lower())
            pixels=np.frombuffer(bytes(12),dtype=np.uint8).reshape(2,2,3)
            self.frame=PreparedLighting(self.requested,pixels,10)
        return version
    def selection(self):return LightingSelection(self.frame,self.requested,self.ready,self.failure)


class StatusMotionRendererTests(unittest.TestCase):
    def setUp(self):
        self.snapshot={'schema':1,'records':[observation('lights.'+name,'off')
            for name in ('tall','small','soldering','ceiling')]+[
            observation('cheerlights.color','#ffffff'),observation('wardrobe.door','open')]}
        self.geometry=response_key(self.snapshot,NOW,'open')
        self.clock=10;self.preparer=StablePreparer();self.region_preparer=StablePreparer()
        self.base=np.frombuffer(bytes([20])*(1080*1920*3),dtype=np.uint8).reshape(1080,1920,3)
        self.phases=[];self.statuses=[];self.after_project=None
        reference=SimpleNamespace(scene_sha256=SCENE,geometry_sha256=self.geometry,exposure=1.05)
        motion=SimpleNamespace(_reference=reference,synthetic_fixture=False,complete_cycle=True,
            _phases=dict.fromkeys(range(320)),_external_preparation=True,
            render_selection=lambda selected,index,**kwargs:self.base)
        self.full=MotionFrameRenderer(motion,self.preparer,expected_scene=SCENE,
            wardrobe_pose='open',clock=lambda:self.clock)
        self.region=SimpleNamespace(_reference=reference,width=210,height=90,complete_cycle=True,
            _phases=dict.fromkeys(range(320)),_external_preparation=True,render_selection=self.region_draw)
        self.compositor=SimpleNamespace(scene_sha256=SCENE,geometry_sha256=self.geometry,compose=self.compose)
        self.projector=SimpleNamespace(scene_sha256=SCENE,backend_sha256=BACKEND,project=self.project)

    def region_draw(self,selected,index,**kwargs):
        self.phases.append(index);return np.zeros((90,210,3),np.float32)
    def compose(self,linear,state,**kwargs):
        self.statuses.append(state);return np.full((90,210,3),1 if state=='unknown' else .25,np.float32)
    def project(self,cube,**kwargs):
        if self.after_project:self.after_project()
        return cube[:33,:106].copy()
    def renderer(self,**kwargs):
        kwargs.setdefault('backend','python')
        return TallLampStatusMotionRenderer(self.full,self.region,self.region_preparer,
            self.compositor,self.projector,expected_backend=BACKEND,**kwargs)
    def unknown(self,state='unknown'):
        self.snapshot['records'][0]['value']=state;return self.snapshot

    def test_explicit_diagnostic_only(self):
        with self.assertRaises(ValueError):self.renderer()

    def test_unknown_paints_only_status_region_without_mutating_input(self):
        snapshot=self.unknown();before=copy.deepcopy(snapshot)
        frame=self.renderer(allow_fixture=True)(snapshot,NOW,1.25)
        np.testing.assert_array_equal(frame[488:521,970:1076],display_rgb(np.ones((33,106,3),np.float32),1.05))
        mask=np.ones((1080,1920),bool);mask[488:521,970:1076]=False
        np.testing.assert_array_equal(frame[mask],self.base[mask])
        self.assertEqual(self.snapshot,before);self.assertEqual(self.statuses,['unknown'])
        self.assertFalse(frame.flags.writeable);self.assertFalse(self.base.flags.writeable)
        with self.assertRaises(ValueError):frame.flags.writeable=True
        self.assertEqual(self.phases,[25]);self.assertEqual(self.preparer.requested.mask,0)

    def test_unavailable_then_known_removes_label_and_preserves_old_frame(self):
        render=self.renderer(allow_fixture=True)
        first=render(self.unknown('unavailable'),NOW,15.95);saved=first.tobytes()
        self.assertEqual(self.phases,[319]);self.assertEqual(self.statuses,['unavailable'])
        self.snapshot['records'][0]['value']='on'
        self.assertIs(render(self.snapshot,NOW,16),self.base)
        self.assertEqual(first.tobytes(),saved)
        self.assertEqual(self.preparer.requested.mask,1)

    def test_missing_and_stale_status_never_becomes_observed_off(self):
        render=self.renderer(allow_fixture=True)
        with self.assertRaises(ValueError):render(self.unknown(),NOW+90001,0)
        self.snapshot['records'].pop(0)
        with self.assertRaises(ValueError):render(self.snapshot,NOW,0)
        self.assertEqual(self.preparer.requests,[])

    def test_other_unknown_lamp_and_changed_room_context_remain_unsupported(self):
        render=self.renderer(allow_fixture=True);self.unknown()
        self.snapshot['records'][1]['value']='unknown'
        with self.assertRaises(ValueError):render(self.snapshot,NOW,0)
        self.snapshot['records'][1]['value']='off'
        self.snapshot['records'].append(observation('printers.a1','unavailable'))
        with self.assertRaises(ValueError):render(self.snapshot,NOW,0)
        self.assertEqual(self.phases,[])

    def test_pending_region_does_not_block_or_return_unlabelled_frame(self):
        self.region_preparer.ready=False
        with self.assertRaises(ValueError):self.renderer(allow_fixture=True)(self.unknown(),NOW,0)
        self.assertEqual(len(self.preparer.requests),1);self.assertEqual(self.phases,[])

    def test_pending_full_still_starts_region_preparation(self):
        self.preparer.ready=False
        with self.assertRaises(ValueError):self.renderer(allow_fixture=True)(self.unknown(),NOW,0)
        self.assertEqual(len(self.region_preparer.requests),1);self.assertEqual(self.phases,[])

    def test_expiry_or_supersession_during_projection_refuses_output(self):
        for action in (lambda:setattr(self,'clock',101),
                       lambda:setattr(self.preparer,'ready',False),
                       lambda:setattr(self.region_preparer,'ready',False)):
            with self.subTest(action=action):
                self.clock=10;self.preparer.ready=True;self.region_preparer.ready=True
                self.after_project=action
                with self.assertRaises(ValueError):self.renderer(allow_fixture=True)(self.unknown(),NOW,0)

    def test_incomplete_or_wrong_backend_region_rejected(self):
        self.region.complete_cycle=False
        with self.assertRaises(ValueError):self.renderer(allow_fixture=True)
        self.region.complete_cycle=True;self.projector.backend_sha256='c'*64
        with self.assertRaises(ValueError):self.renderer(allow_fixture=True)

    def test_strided_full_output_is_not_admitted_as_contiguous_storage(self):
        self.base=self.base[:,::-1]
        with self.assertRaises(ValueError):self.renderer(allow_fixture=True)(self.unknown(),NOW,0)

    def test_single_output_assembly_equals_independent_full_copy(self):
        for state in ('unknown','unavailable'):
            with self.subTest(state=state):
                frame=self.renderer(allow_fixture=True)(self.unknown(state),NOW,0)
                expected=self.base.copy()
                expected[488:521,970:1076]=display_rgb(np.full((33,106,3),1 if state=='unknown' else .25,np.float32),1.05)
                self.assertEqual(frame.tobytes(),expected.tobytes())


if __name__=='__main__':unittest.main()
