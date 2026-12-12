# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Synthetic320-phase loader/worker/native lifecycle proof, not room acceptance."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_frame_source import RoomFrameSource
from room_light_response import response_key
from room_motion_lighting import MotionLightResponse
from room_native_runtime import NativeRoomRenderer
from room_native_config import load_offline_runtime, OfflineRoomObserver
from room_state import VALUES
import room_motion_lighting_test as fixtures
from test_room_motion_renderer import NOW, observation

BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


def sha(raw):return hashlib.sha256(raw).hexdigest()


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.MotionLightingTest(methodName='runTest')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.root=self.fixture.root
        self.snapshot={'schema':1,'records':[observation(channel,'unknown') for channel in VALUES]}
        self.values={row['channel']:row for row in self.snapshot['records']}
        for name in ('tall','small','soldering','ceiling'):self.values['lights.'+name]['value']='off'
        self.values['cheerlights.color']['value']='#ffffff'
        self.values['wardrobe.door']['value']='open'
        self.scene=sha(b'original synthetic native room test source')
        (self.root/'scene.js').write_bytes(b'original synthetic native room test source')
        self.geometry=response_key(self.snapshot,NOW,'open')
        self.fixture.fixture.manifest.update(scene_sha256=self.scene,geometry_sha256=self.geometry)
        reference=self.fixture.fixture.load(expected_scene=self.scene,expected_geometry=self.geometry)
        manifest=copy.deepcopy(self.fixture.manifest)
        manifest.update(scene_sha256=self.scene,geometry_sha256=self.geometry,
            reference_response_sha256=reference.manifest_sha256,complete_cycle=True)
        for index in range(320):
            phase=copy.deepcopy(self.fixture.phase)
            phase.update(index=index,seconds=index/20,payload_file=f'phase-{index}.lz4')
            raw=json.dumps(phase).encode()
            (self.root/f'phase-{index}.json').write_bytes(raw)
            (self.root/f'phase-{index}.lz4').write_bytes(self.fixture.encoded)
            manifest['phases'].append(dict(index=index,seconds=index/20,file=f'phase-{index}.json',
                bytes=len(raw),sha256=sha(raw)))
        self.motion_raw=json.dumps(manifest).encode()
        (self.root/'motion.json').write_bytes(self.motion_raw)

    def motion(self):
        result=MotionLightResponse(self.root/'motion.json',self.root/'response.json',
            expected_manifest_sha256=sha(self.motion_raw),expected_scene=self.scene,
            expected_geometry=self.geometry,expected_size=(8,4),max_asset_bytes=1024*1024,
            allow_fixture=True,native_executable=BINARY)
        self.addCleanup(result.close)
        return result

    def runtime(self,**changes):
        options=dict(expected_scene=self.scene,wardrobe_pose='open',native_executable=BINARY,
                     max_asset_bytes=1024*1024,allow_fixture=True,clock=lambda:10)
        result=NativeRoomRenderer(self.motion(),**{**options,**changes})
        self.addCleanup(result.close)
        return result

    def config(self):
        return dict(schema=1,kind='ambient-room-native-offline-runtime',synthetic_fixture=True,
            source='scene.js',scene_sha256=self.scene,geometry_sha256=self.geometry,
            motion=dict(file='motion.json',sha256=sha(self.motion_raw)),
            reference=dict(file='response.json',sha256=sha((self.root/'response.json').read_bytes())),
            wardrobe_pose='open',values=[{k:v for k,v in row.items() if k not in ('observed_at','expires_at')}
                                        for row in self.snapshot['records']])

    def test_actual_workers_native_pixels_immutable_old_frame_and_cleanup(self):
        runtime=self.runtime()
        with self.assertRaises(RuntimeError):runtime(self.snapshot,NOW,0)
        with runtime:
            image=runtime.prime(self.snapshot,NOW,0,timeout=1)
            self.assertEqual(image.tobytes(),self.fixture.expected(0,'#ffffff').tobytes())
            before=image.tobytes()
            self.values['lights.tall']['value']='on'
            changed=runtime.prime(self.snapshot,NOW,.05,timeout=1)
            self.assertEqual(changed.tobytes(),self.fixture.expected(1,'#ffffff').tobytes())
            self.assertEqual(image.tobytes(),before)
            with self.assertRaises(ValueError):image.setflags(write=True)
            with self.assertRaises(RuntimeError):runtime.start()
        self.assertFalse(runtime.preparer._thread.is_alive())
        self.assertEqual(runtime.motion._native.process.returncode,0)
        self.assertEqual(runtime.motion._reference._native.process.returncode,0)
        runtime.close()
        with self.assertRaises(RuntimeError):runtime(self.snapshot,NOW,0)

    def test_unsupported_context_and_status_select_holding_not_previous_room(self):
        with self.runtime() as runtime:
            runtime.prime(self.snapshot,NOW,0,timeout=1)
            provider=RoomFrameSource(lambda:self.snapshot,runtime,np.full((4,8,3),80,np.uint8),
                np.full((4,8,3),160,np.uint8),width=8,height=4,now=lambda:NOW)
            self.assertEqual(provider.frame(0)[1],'room')
            self.values['panda.presence']['value']='present'
            image,state=provider.frame(.05)
            self.assertEqual(state,'holding');self.assertTrue(np.all(image==80))
            self.values['panda.presence']['value']='unknown'
            self.values['lights.tall']['value']='unavailable'
            self.assertEqual(provider.frame(.1)[1],'holding')
            self.snapshot['records']=[]
            self.assertEqual(provider.frame(.15)[1],'unavailable')

    def test_slow_lighting_keeps_native_motion_and_latest_request_without_black(self):
        with self.runtime() as runtime:
            runtime.prime(self.snapshot,NOW,0,timeout=1)
            entered,release=threading.Event(),threading.Event()
            original=runtime.preparer.response.render
            def slow(mask,color):
                entered.set()
                if not release.wait(2):raise RuntimeError('test did not release lighting')
                return original(mask,color)
            provider=RoomFrameSource(lambda:self.snapshot,runtime,np.zeros((4,8,3),np.uint8),
                np.full((4,8,3),160,np.uint8),width=8,height=4,now=lambda:NOW)
            with patch.object(runtime.preparer.response,'render',side_effect=slow):
                try:
                    self.values['lights.tall']['value']='on'
                    image,state=provider.frame(.05)
                    self.assertEqual(state,'room-updating')
                    self.assertTrue(np.any(image))
                    self.assertTrue(entered.wait(1))
                    self.values['cheerlights.color']['value']='#00ff80'
                    image,state=provider.frame(.1)
                    self.assertEqual(state,'room-updating')
                    self.assertTrue(np.any(image))
                    self.assertFalse(runtime.preparer.selection().current)
                finally:release.set()
                self.assertTrue(runtime.preparer.wait_current(1).current)
                image,state=provider.frame(.15)
                self.assertEqual(state,'room')
                self.assertTrue(np.any(image))
                self.assertEqual(runtime.preparer.selection().frame.request.color,'#00ff80')

    def test_refuses_unadmitted_fixture_and_python_or_wrong_native_part(self):
        with self.assertRaises(ValueError):self.runtime(allow_fixture=False)
        with self.assertRaises(ValueError):self.runtime(native_executable='/nonexistent/ambient-room')
        with self.assertRaises(ValueError):self.runtime(status=object())
        with self.assertRaises(ValueError):self.runtime(player=object())

    def test_combined_admission_failure_closes_owned_native_children(self):
        motion=self.motion()
        with self.assertRaises(ValueError):
            NativeRoomRenderer(motion,expected_scene=self.scene,wardrobe_pose='open',
                native_executable=BINARY,max_asset_bytes=1,allow_fixture=True)
        self.assertEqual(motion._native.process.returncode,0)
        self.assertTrue(motion._reference._closed)

    def test_shutdown_timeout_keeps_worker_owned_pipe_until_joined(self):
        runtime=self.runtime(shutdown_timeout=0)
        runtime.start()
        entered,release=threading.Event(),threading.Event()
        original=runtime.preparer.response.render
        def delayed(*args):
            entered.set();release.wait(2);return original(*args)
        runtime.preparer.response.render=delayed
        runtime.preparer.request(0,'#ffffff',valid_until=100)
        self.assertTrue(entered.wait(1))
        try:
            with self.assertRaises(RuntimeError):runtime.close()
            self.assertIsNone(runtime.motion._native.process.poll())
        finally:
            release.set();runtime.preparer._thread.join(2)
            runtime.close()
        self.assertEqual(runtime.motion._native.process.returncode,0)

    def test_source_bound_config_and_fixed_observer_do_not_renew_freshness(self):
        path=self.root/'runtime.json';path.write_text(json.dumps(self.config()))
        runtime,snapshot=load_offline_runtime(path,native_executable=BINARY,
            max_asset_bytes=1024*1024,now=NOW,expected_size=(8,4))
        self.addCleanup(runtime.close)
        with runtime:
            image=runtime.prime(snapshot,NOW,0,timeout=1)
            self.assertEqual(image.tobytes(),self.fixture.expected(0,'#ffffff').tobytes())
        observer=OfflineRoomObserver(snapshot)
        self.assertEqual(observer.snapshot()['records'],[])
        observer.start();original=observer.snapshot()
        snapshot['records'][0]['value']='on'
        self.assertEqual(observer.snapshot(),original)
        observer.close()
        self.assertEqual(observer.snapshot()['records'],[])
        with self.assertRaises(RuntimeError):observer.start()

    def test_config_refuses_changed_source_digest_missing_channel_and_false_fixture(self):
        path=self.root/'runtime.json'
        mutations=(lambda c:c.update(scene_sha256='f'*64),
                   lambda c:c.update(synthetic_fixture=False),
                   lambda c:c['motion'].update(sha256='f'*64),
                   lambda c:c['values'].pop(),
                   lambda c:c['values'][0].update(expires_at=NOW+90000))
        for mutate in mutations:
            config=self.config();mutate(config);path.write_text(json.dumps(config))
            with self.assertRaises(ValueError):
                load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,
                                     now=NOW,expected_size=(8,4))

    def test_config_rejects_unprepared_combinations_before_starting_native(self):
        path=self.root/'runtime.json'
        changes={'monitors.working':'music','monitors.soldering':'printing',
                 'outside.time':'night','outside.weather':'rain',
                 'printers.a1':'printing','printers.h2c':'paused',
                 'panda.presence':'present','riley.presence':'present',
                 'heating.demand':'on','heating.temperature':'unavailable',
                 'christmas.mode':'on','wardrobe.door':'closed','scalextric.mode':'on'}
        for channel,value in changes.items():
            config=self.config()
            next(row for row in config['values'] if row['channel']==channel)['value']=value
            path.write_text(json.dumps(config))
            with self.subTest(channel=channel),patch('room_native_config.MotionLightResponse') as loader:
                with self.assertRaises(ValueError):
                    load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,
                                         now=NOW,expected_size=(8,4))
                loader.assert_not_called()

    def test_config_retains_parameterised_lights_and_cheerlights_admission(self):
        class Admitted(Exception):pass
        path=self.root/'runtime.json'
        for mask in range(16):
            config=self.config()
            for row in config['values']:
                if row['channel'].startswith('lights.'):
                    index=('lights.tall','lights.small','lights.soldering','lights.ceiling').index(row['channel'])
                    row['value']='on' if mask & (1<<index) else 'off'
                elif row['channel']=='cheerlights.color':row['value']='#83c5ff'
            path.write_text(json.dumps(config))
            with self.subTest(mask=mask),patch('room_native_config.MotionLightResponse',side_effect=Admitted) as loader:
                with self.assertRaises(Admitted):
                    load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,
                                         now=NOW,expected_size=(8,4))
                loader.assert_called_once()

    def test_optional_status_requires_qualified_camera_before_loading_parts(self):
        path=self.root/'runtime.json';config=self.config();config['status']={}
        path.write_text(json.dumps(config))
        with patch('room_native_status_config.load_status_parts') as status_loader, \
             patch('room_native_config.MotionLightResponse') as motion_loader:
            with self.assertRaisesRegex(ValueError,'exact1080p'):
                load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,
                                     now=NOW,expected_size=(8,4))
            status_loader.assert_not_called();motion_loader.assert_not_called()

    def test_optional_status_is_transferred_or_closed_on_partial_assembly_failure(self):
        path=self.root/'runtime.json';config=self.config()
        config['status']=dict(file='status.json',sha256='a'*64)
        path.write_text(json.dumps(config))
        for fail in ('motion','runtime',None):
            status=SimpleNamespace(motion=SimpleNamespace(close=Mock()),
                                   projector=SimpleNamespace(close=Mock()))
            motion=SimpleNamespace(close=Mock());runtime=object()
            with self.subTest(fail=fail), \
                 patch('room_native_status_config.load_status_parts',return_value=status) as status_loader, \
                 patch('room_native_config.MotionLightResponse',return_value=motion,
                       side_effect=ValueError('assembly') if fail=='motion' else None), \
                 patch('room_native_config.NativeRoomRenderer',return_value=runtime,
                       side_effect=ValueError('assembly') if fail=='runtime' else None) as runtime_loader:
                if fail is not None:
                    with self.assertRaisesRegex(ValueError,'assembly'):
                        load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
                    status.motion.close.assert_called_once();status.projector.close.assert_called_once()
                    if fail=='runtime':motion.close.assert_called_once()
                else:
                    result,_=load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
                    self.assertIs(result,runtime)
                    self.assertIs(runtime_loader.call_args.kwargs['status'],status)
                    status.motion.close.assert_not_called();status.projector.close.assert_not_called()
                    motion.close.assert_not_called()
                self.assertEqual(status_loader.call_args.kwargs['expected_scene'],self.scene)
                self.assertEqual(status_loader.call_args.kwargs['expected_geometry'],self.geometry)

    def test_optional_player_and_status_share_assembly_and_cleanup(self):
        path=self.root/'runtime.json';config=self.config()
        config.update(status=dict(file='status.json',sha256='a'*64),
                      player=dict(file='player.json',sha256='b'*64))
        path.write_text(json.dumps(config))
        for fail in (False,True):
            status=SimpleNamespace(motion=SimpleNamespace(close=Mock()),projector=SimpleNamespace(close=Mock()))
            player=SimpleNamespace(artwork=SimpleNamespace(close=Mock()),screen=SimpleNamespace(
                _sampler=SimpleNamespace(close=Mock()),_projector=SimpleNamespace(close=Mock())))
            motion=SimpleNamespace(close=Mock());runtime=object()
            with self.subTest(fail=fail), \
                 patch('room_native_status_config.load_status_parts',return_value=status), \
                 patch('room_native_player_config.load_player_parts',return_value=player) as player_loader, \
                 patch('room_native_config.MotionLightResponse',return_value=motion), \
                 patch('room_native_config.NativeRoomRenderer',return_value=runtime,
                       side_effect=ValueError('assembly') if fail else None) as runtime_loader:
                if fail:
                    with self.assertRaisesRegex(ValueError,'assembly'):
                        load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
                else:
                    result,_=load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
                    self.assertIs(result,runtime)
                self.assertIs(runtime_loader.call_args.kwargs['player'],player)
                self.assertIs(runtime_loader.call_args.kwargs['status'],status)
                self.assertEqual(len(player_loader.call_args.kwargs['snapshot']['records']),18)
                for component in (motion,status.motion,status.projector,player.artwork,
                                  player.screen._sampler,player.screen._projector):
                    if fail:component.close.assert_called_once()
                    else:component.close.assert_not_called()

    def test_lighting_player_loader_transfers_ownership_or_cleans_failed_assembly(self):
        path=self.root/'runtime.json';config=self.config()
        config['lighting_player']=dict(file='lighting-player.json',sha256='b'*64)
        path.write_text(json.dumps(config))
        for fail in (False,True):
            parts=SimpleNamespace(artwork=SimpleNamespace(close=Mock()),region=SimpleNamespace(close=Mock()))
            motion=SimpleNamespace(close=Mock());runtime=object()
            with self.subTest(fail=fail), \
                 patch('room_native_lighting_player_config.load_lighting_player_parts',return_value=parts) as loader, \
                 patch('room_native_config.MotionLightResponse',return_value=motion), \
                 patch('room_native_config.NativeRoomRenderer',return_value=runtime,
                       side_effect=ValueError('assembly') if fail else None) as runtime_loader:
                if fail:
                    with self.assertRaisesRegex(ValueError,'assembly'):
                        load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
                else:
                    result,_=load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
                    self.assertIs(result,runtime)
                self.assertIs(runtime_loader.call_args.kwargs['lighting_player'],parts)
                self.assertEqual(loader.call_args.kwargs['expected_geometry'],self.geometry)
                for component in (parts.artwork,parts.region,motion):
                    if fail:component.close.assert_called_once()
                    else:component.close.assert_not_called()

    def test_two_player_implementations_are_refused_before_loading_assets(self):
        config=self.config()
        config.update(player=dict(file='old.json',sha256='a'*64),
                      lighting_player=dict(file='new.json',sha256='b'*64))
        path=self.root/'runtime.json';path.write_text(json.dumps(config))
        with patch('room_native_config.MotionLightResponse') as loader:
            with self.assertRaisesRegex(ValueError,'exactly one'):
                load_offline_runtime(path,native_executable=BINARY,max_asset_bytes=1024*1024,now=NOW)
            loader.assert_not_called()


if __name__=='__main__':unittest.main()
