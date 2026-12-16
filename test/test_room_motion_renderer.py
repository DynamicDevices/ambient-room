# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Prepared-component handoff tests; fake motion pixels, not native acceptance."""
import copy
import datetime
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_frame_source import RoomFrameSource
from room_light_response import response_key
from room_motion_renderer import MotionFrameRenderer
from room_prepare import LightingRequest, PreparedLighting, LightingSelection
from room_state import source

NOW=1796900000000
SCENE='a'*64


def observation(channel,value,**extras):
    return dict(schema=1,channel=channel,source=source(channel),value=value,
        observed_at=datetime.datetime.fromtimestamp(NOW/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),
        expires_at=NOW+90000,**extras)


class Preparer:
    def __init__(self):self.ready=True;self.requests=[];self.failure=None
    def request(self,mask,color,*,valid_until):
        self.requested=LightingRequest(1,mask,color.lower(),valid_until)
        self.requests.append(self.requested)
        return 1
    def selection(self):
        prepared = self.requested if self.ready else LightingRequest(0,0,'#ffffff',100)
        frame=PreparedLighting(prepared,np.zeros((2,2,3),np.uint8),10)
        return LightingSelection(frame,self.requested,self.ready,self.failure)


class MotionRendererTests(unittest.TestCase):
    def setUp(self):
        self.snapshot={'schema':1,'records':[observation('lights.'+name,'off')
            for name in ('tall','small','soldering','ceiling')]+[
            observation('cheerlights.color','#ffffff'),observation('wardrobe.door','open')]}
        self.drawn=[];self.preparer=Preparer()
        self.motion=SimpleNamespace(_reference=SimpleNamespace(scene_sha256=SCENE,
            geometry_sha256=response_key(self.snapshot,NOW,'open')),
            synthetic_fixture=False,complete_cycle=True,_phases=dict.fromkeys(range(320)),
            _external_preparation=True,render_selection=self.draw)
    def draw(self,selected,index,**options):
        self.drawn.append((selected,index));return np.ones((2,2,3),np.uint8)
    def renderer(self,**options):
        return MotionFrameRenderer(self.motion,self.preparer,expected_scene=SCENE,
                                   wardrobe_pose='open',clock=lambda:10,**options)

    def test_exact_context_and_all_motion_indices(self):
        render=self.renderer()
        for i in range(320):render(self.snapshot,NOW,i/20)
        self.assertEqual([row[1] for row in self.drawn],list(range(320)))
        render(self.snapshot,NOW,16)
        self.assertEqual(self.drawn[-1][1],0)
        self.assertEqual(self.preparer.requests[-1].valid_until,100)

    def test_patch_handoff_retains_exact_phase_and_context_admission(self):
        calls=[]
        def draw(selected,index,**options):
            calls.append((selected,index,options))
            return np.ones((2,2,3),np.uint8)
        self.motion.render_selection=draw
        render=self.renderer()
        patch=(0,0,np.zeros((1,1,3),np.uint8))
        render.render_with_patch(self.snapshot,NOW,.05,patch)
        self.assertEqual(calls[-1][1],1)
        self.assertIs(calls[-1][2]['rgb_patch'],patch)
        expired=copy.deepcopy(self.snapshot)
        for row in expired['records']: row['expires_at']=NOW
        with self.assertRaises(ValueError):
            render.render_with_patch(expired,NOW,.05,patch)
        self.assertEqual(len(calls),1)

    def test_current_light_and_rgb_changes_do_not_change_context(self):
        render=self.renderer();candidate=copy.deepcopy(self.snapshot)
        candidate['records'][0]['value']='on'
        candidate['records'][2]['value']='on'
        candidate['records'][4]['value']='#00FF80'
        render(candidate,NOW,.05)
        self.assertEqual(self.preparer.requests[-1].mask,5)
        self.assertEqual(self.preparer.requests[-1].color,'#00ff80')

    def test_nonlighting_context_changes_never_reuse_the_pets_cohort(self):
        changes={'printers.a1':'printing','printers.h2c':'unavailable',
            'outside.weather':'rain','outside.time':'day','panda.presence':'present',
            'riley.presence':'present','christmas.mode':'on','scalextric.mode':'on',
            'monitors.working':'project','monitors.soldering':'printing',
            'heating.demand':'on','heating.temperature':18}
        for channel,value in changes.items():
            with self.subTest(channel=channel),self.assertRaises(ValueError):
                candidate=copy.deepcopy(self.snapshot)
                candidate['records'].append(observation(channel,value,**({'unit':'C'} if channel=='heating.temperature' else {})))
                self.renderer()(candidate,NOW,0)
        self.assertEqual(self.preparer.requests,[])
        self.assertEqual(self.drawn,[])

    def test_unknown_lamp_cannot_be_substituted_as_observed_off(self):
        for value in ('unknown','unavailable'):
            candidate=copy.deepcopy(self.snapshot);candidate['records'][0]['value']=value
            with self.subTest(value=value),self.assertRaises(ValueError):self.renderer()(candidate,NOW,0)
        self.assertEqual(self.drawn,[])

    def test_printer_progress_cannot_be_silently_kept_from_another_context(self):
        candidate=copy.deepcopy(self.snapshot)
        candidate['records'].append(observation('printers.a1','printing',progress=10))
        self.motion._reference.geometry_sha256=response_key(candidate,NOW,'open')
        render=self.renderer()
        candidate['records'][-1]['progress']=80
        with self.assertRaises(ValueError):render(candidate,NOW,0)
        self.assertEqual(self.drawn,[])

    def test_failed_wardrobe_context_does_not_change_last_drawn_pose(self):
        render=self.renderer();candidate=copy.deepcopy(self.snapshot)
        candidate['records'][-1]['value']='closed'
        with self.assertRaises(ValueError):render(candidate,NOW,0)
        self.assertEqual(render.wardrobe_pose,'open')

    def test_pending_generation_keeps_motion_with_explicit_updating_status(self):
        render=self.renderer()
        frame=RoomFrameSource(lambda:self.snapshot,render,np.full((2,2,3),2,np.uint8),
            np.full((2,2,3),3,np.uint8),width=2,height=2,now=lambda:NOW)
        self.preparer.ready=False
        image,status=frame.frame(0)
        self.assertEqual(status,'room-updating')
        self.assertFalse(self.drawn[-1][0].current)
        self.assertEqual(self.drawn[-1][1],0)
        self.assertTrue(np.all(image > 0))
        self.assertFalse(image.flags.writeable)
        frame.frame(.05)
        self.assertEqual(self.drawn[-1][1],1)
        self.preparer.ready=True
        image,status=frame.frame(.1)
        self.assertEqual((status,int(image[0,0,0])),('room',1))

    def test_pending_error_or_missing_reference_does_not_reuse_prior_room(self):
        render=self.renderer()
        self.preparer.ready=False
        self.preparer.failure='render-failed'
        with self.assertRaises(ValueError):render(self.snapshot,NOW,0)
        self.assertEqual(render.presentation_state,'holding')
        self.assertEqual(self.drawn,[])

    def test_fixture_partial_cycle_source_and_ownership_refused(self):
        for field,value in [('synthetic_fixture',True),('complete_cycle',False),
                            ('_phases',{0:None,1:None}),('_external_preparation',False)]:
            with self.subTest(field=field):
                previous=getattr(self.motion,field);setattr(self.motion,field,value)
                with self.assertRaises(ValueError):self.renderer()
                setattr(self.motion,field,previous)
        self.motion._reference.scene_sha256='b'*64
        with self.assertRaises(ValueError):self.renderer()

    def test_fixture_opt_in_never_waives_complete_cycle(self):
        self.motion.synthetic_fixture=True
        self.renderer(allow_fixture=True)
        self.motion.complete_cycle=False
        with self.assertRaises(ValueError):self.renderer(allow_fixture=True)

    def test_no_blocking_wait_or_worker_start_interface_is_used(self):
        self.preparer.start=lambda: self.fail('unexpected worker start')
        self.preparer.wait_current=lambda *_:self.fail('unexpected writer wait')
        self.renderer()(self.snapshot,NOW,0)
        self.assertEqual(len(self.drawn),1)
