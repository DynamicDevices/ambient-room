# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Offline context selection: synthetic lifecycle tests, not live qualification."""
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1]/'scripts/guest'))
from room_native_contexts import NativeRoomContexts
from room_native_config import load_offline_runtime
from room_light_response import response_key
from room_frame_source import RoomFrameSource
from room_state import VALUES, MAX_AGE
from test_room_motion_renderer import NOW, observation
import test_room_native_runtime as runtime_fixtures

sha = runtime_fixtures.sha

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


def snapshot(**changes):
    result = {'schema': 1, 'records': [observation(channel, 'unknown') for channel in VALUES]}
    values = {row['channel']: row for row in result['records']}
    values['wardrobe.door']['value'] = 'open'
    for channel, value in changes.items():
        values[channel]['value'] = value
    return result


def member(state, pose='open', player=False):
    key = response_key(state, NOW, pose)
    return dict(path=Path('/synthetic')/key, sha256='a'*64,
                geometry=key, pose=pose, has_player=player)


class ContextSelectionTests(unittest.TestCase):
    def setUp(self):
        self.a = snapshot()
        self.b = snapshot(**{'panda.presence': 'present'})
        self.events = []
        self.graphs = []

    def runtime(self, states=None):
        owner = NativeRoomContexts(states or [member(self.a), member(self.b)],
            native_executable='/synthetic/native', max_asset_bytes=1024, expected_size=(8, 4))
        self.addCleanup(owner.close)
        return owner

    def load(self, path, **options):
        label = path.name
        graph = Mock()
        graph.player = None
        graph.presentation_state = 'room'
        graph.start.side_effect = lambda: self.events.append(('start', label))
        graph.close.side_effect = lambda: self.events.append(('close', label))
        graph.return_value = np.full((4, 8, 3), len(self.graphs)+1, np.uint8)
        graph.prime.side_effect = lambda state,now,elapsed,timeout:graph(state,now,elapsed)
        self.graphs.append(graph)
        self.events.append(('load', label))
        self.assertEqual(options['expected_config_sha256'], 'a'*64)
        return graph, {}

    @patch('room_native_config.load_offline_runtime')
    def test_playback_startup_delegates_to_owned_graph_and_remembers_frame(self, load):
        load.side_effect = self.load
        owner = self.runtime()
        playback = {'samplePosition':0}
        with owner:
            # Startup must delegate playback priming, not just base lighting.
            def load_player(*args,**kwargs):
                graph,initial = self.load(*args,**kwargs)
                graph.prime_with_playback.side_effect = lambda state,now,elapsed,audio,timeout:graph(state,now,elapsed)
                return graph,initial
            load.side_effect = load_player
            image = owner.prime_with_playback(self.a,NOW,0,playback,timeout=1)
            self.assertEqual(image.shape,(4,8,3))
            graph = self.graphs[-1]
            self.assertIs(graph.prime_with_playback.call_args.args[3],playback)
            graph.prime.assert_not_called()
            self.assertIsNotNone(owner._previous)

    @patch('room_native_config.load_offline_runtime')
    def test_selects_reuses_parameters_and_closes_before_next_load(self, load):
        load.side_effect = self.load
        owner = self.runtime()
        with owner:
            first = owner.prime(self.a, NOW, 0,timeout=1)
            changed = copy.deepcopy(self.a)
            for row in changed['records']:
                if row['channel'] == 'lights.tall': row['value'] = 'on'
                if row['channel'] == 'cheerlights.color': row['value'] = '#ff00ff'
            np.testing.assert_array_equal(owner(changed, NOW, .05), first)
            self.assertEqual(load.call_count, 1)
            second = owner.prime(self.b, NOW, .1,timeout=1)
            self.assertFalse(np.array_equal(first, second))
            key_a, key_b = member(self.a)['geometry'], member(self.b)['geometry']
            self.assertEqual(self.events[:5], [('load',key_a), ('start',key_a),
                ('close',key_a), ('load',key_b), ('start',key_b)])
        self.assertEqual(self.events[-1], ('close', key_b))
        with self.assertRaises(RuntimeError): owner.start()

    @patch('room_native_config.load_offline_runtime')
    def test_unsupported_and_expired_inputs_never_return_previous_pixels(self, load):
        load.side_effect = self.load
        owner = self.runtime()
        current = copy.deepcopy(self.a)
        with owner:
            owner.prime(current,NOW,0,timeout=1)
            source = RoomFrameSource(lambda:current, owner,
                np.full((4,8,3),80,np.uint8), np.full((4,8,3),160,np.uint8),
                width=8,height=4,now=lambda:NOW)
            self.assertEqual(source.frame(0)[1], 'room')
            current['records'] = snapshot(**{'riley.presence':'present'})['records']
            image, state = source.frame(.05)
            self.assertEqual(state, 'holding'); self.assertTrue(np.all(image == 80))
            self.assertEqual(load.call_count, 1)
            source.now = lambda: NOW+MAX_AGE+1
            image, state = source.frame(.1)
            self.assertEqual(state, 'unavailable'); self.assertTrue(np.all(image == 160))

    @patch('room_native_config.load_offline_runtime')
    def test_failed_activation_is_latched_and_partial_graph_closed(self, load):
        graph = Mock(player=None)
        graph.start.side_effect = RuntimeError('failed start')
        load.return_value = graph, {}
        with self.runtime() as owner:
            with self.assertRaisesRegex(ValueError,'no unchanged automatic retry'):
                owner.prime(self.a,NOW,0,timeout=1)
            graph.close.assert_called_once()
            with self.assertRaisesRegex(ValueError,'no unchanged automatic retry'):
                owner(self.a,NOW,.05)
            self.assertEqual(load.call_count,1)

    @patch('room_native_config.load_offline_runtime')
    def test_failed_context_can_recover_after_a_different_successful_context(self, load):
        attempts = 0
        def attempt(path, **options):
            nonlocal attempts
            attempts += 1
            if attempts == 1:raise ValueError('bad prepared asset')
            return self.load(path,**options)
        load.side_effect = attempt
        with self.runtime() as owner:
            with self.assertRaises(ValueError):owner.prime(self.a,NOW,0,timeout=1)
            with self.assertRaises(ValueError):owner(self.a,NOW,.05)
            self.assertEqual(attempts,1)
            owner.prime(self.b,NOW,.1,timeout=1)
            owner.prime(self.a,NOW,.15,timeout=1)
            self.assertEqual(attempts,3)

    @patch('room_native_config.load_offline_runtime')
    def test_failed_partial_cleanup_remains_owned_until_explicit_close(self, load):
        graph = Mock(player=None)
        graph.start.side_effect = RuntimeError('failed start')
        graph.close.side_effect = RuntimeError('failed cleanup')
        load.return_value = graph, {}
        owner = self.runtime();owner.start()
        with self.assertRaises((ValueError,RuntimeError)):owner.prime(self.a,NOW,0,timeout=1)
        self.assertIs(owner._active,graph)
        with self.assertRaisesRegex(RuntimeError,'not active'):owner(self.b,NOW,.05)
        self.assertEqual(load.call_count,1)
        graph.close.side_effect = None
        owner.close()
        self.assertIsNone(owner._active)

    @patch('room_native_config.load_offline_runtime')
    def test_failed_retirement_keeps_ownership_and_prevents_next_load(self, load):
        load.side_effect = self.load
        owner = self.runtime(); owner.start(); owner.prime(self.a,NOW,0,timeout=1)
        graph = self.graphs[0]
        graph.close.side_effect = RuntimeError('worker still owns pipe')
        with self.assertRaises((ValueError,RuntimeError)): owner.prime(self.b,NOW,.05,timeout=1)
        self.assertIs(owner._active,graph)
        self.assertEqual(load.call_count,1)
        with self.assertRaises(RuntimeError): owner(self.a,NOW,.1)
        graph.close.side_effect = None
        owner.close()
        graph.close.assert_called_with()

    @patch('room_native_config.load_offline_runtime')
    def test_unknown_wardrobe_holds_last_pose_and_ambiguous_start_holds(self, load):
        load.side_effect = self.load
        unknown = snapshot(**{'wardrobe.door':'unknown'})
        states = [member(unknown,'open'), member(unknown,'closed'), member(self.a)]
        with self.runtime(states) as owner:
            with self.assertRaisesRegex(ValueError,'no unique'): owner(unknown,NOW,0)
            load.assert_not_called()
            owner.prime(self.a,NOW,.05,timeout=1)
            owner.prime(unknown,NOW,.1,timeout=1)
            self.assertEqual(owner._pose,'open')
            self.assertEqual(load.call_count,2)

    @patch('room_native_config.load_offline_runtime')
    def test_optional_player_routes_actual_selected_graph(self, load):
        load.side_effect = self.load
        music = snapshot(**{'monitors.soldering':'music'})
        with self.runtime([member(self.a),member(music,player=True)]) as owner:
            self.assertTrue(owner.has_prepared_player)
            owner.prime(self.a,NOW,0,timeout=1)
            owner.render_with_playback(self.a,NOW,0,{'clock':'test'})
            owner.prime(music,NOW,.05,timeout=1)
            with self.assertRaisesRegex(ValueError,'no prepared player'):
                owner.render_with_playback(music,NOW,.05,{'clock':'test'})
            graph = self.graphs[-1]; graph.player = object()
            owner.render_with_playback(music,NOW,.1,{'clock':'test'})
            graph.render_with_playback.assert_called_once_with(music,NOW,.1,{'clock':'test'})

    @patch('room_native_config.load_offline_runtime')
    def test_slow_load_does_not_block_frames_and_only_latest_request_loads(self, load):
        entered,release = threading.Event(),threading.Event()
        third = snapshot(**{'riley.presence':'present'})
        def delayed(path,**options):
            if not self.graphs:
                entered.set()
                if not release.wait(2):raise RuntimeError('test release timeout')
            return self.load(path,**options)
        load.side_effect = delayed
        owner = self.runtime([member(self.a),member(self.b),member(third)])
        with owner:
            try:
                with self.assertRaises(ValueError):owner(self.a,NOW,0)
                self.assertTrue(entered.wait(1))
                start = time.monotonic()
                with self.assertRaises(ValueError):owner(self.b,NOW,.05)
                with self.assertRaises(ValueError):owner(third,NOW,.1)
                self.assertLess(time.monotonic()-start,.2)
                self.assertEqual(load.call_count,1)
            finally:release.set()
            owner.prime(third,NOW,.15,timeout=1)
            keys = [event[1] for event in self.events if event[0]=='load']
            self.assertEqual(keys,[member(self.a)['geometry'],member(third)['geometry']])
            self.assertEqual(self.events[2],('close',member(self.a)['geometry']))
            self.assertEqual(owner._pose,'open')
            self.assertEqual(load.call_count,2)

    @patch('room_native_config.load_offline_runtime')
    def test_unsupported_request_cancels_pending_publication(self, load):
        entered,release = threading.Event(),threading.Event()
        def delayed(path,**options):
            entered.set()
            if not release.wait(2):raise RuntimeError('test release timeout')
            return self.load(path,**options)
        load.side_effect = delayed
        with self.runtime() as owner:
            try:
                with self.assertRaises(ValueError):owner(self.a,NOW,0)
                self.assertTrue(entered.wait(1))
                with self.assertRaisesRegex(ValueError,'no unique'):
                    owner(snapshot(**{'riley.presence':'present'}),NOW,.05)
            finally:release.set()
            with owner._condition:
                self.assertTrue(owner._condition.wait_for(
                    lambda:self.graphs and self.graphs[0].close.called and owner._active is None,1))
            self.assertIsNone(owner._key)
            self.assertIsNone(owner._pose)
            self.assertEqual(load.call_count,1)

    @patch('room_native_config.load_offline_runtime')
    def test_expired_pending_request_is_retired_without_publication(self, load):
        entered,release = threading.Event(),threading.Event()
        instant = [0.]
        def delayed(path,**options):
            entered.set()
            if not release.wait(2):raise RuntimeError('test release timeout')
            return self.load(path,**options)
        load.side_effect = delayed
        owner = self.runtime();owner._clock=lambda:instant[0]
        with owner:
            try:
                with self.assertRaises(ValueError):owner(self.a,NOW,0)
                self.assertTrue(entered.wait(1))
                instant[0]=MAX_AGE/1000+1
            finally:release.set()
            with owner._condition:
                self.assertTrue(owner._condition.wait_for(
                    lambda:self.graphs and self.graphs[0].close.called and owner._active is None,1))
            self.assertIsNone(owner._key)
            self.assertIsNone(owner._pose)
            self.assertEqual(load.call_count,1)

    @patch('room_native_config.load_offline_runtime')
    def test_shutdown_timeout_retains_loader_ownership_until_joined(self, load):
        entered,release = threading.Event(),threading.Event()
        def delayed(path,**options):
            entered.set()
            if not release.wait(2):raise RuntimeError('test release timeout')
            return self.load(path,**options)
        load.side_effect = delayed
        owner = self.runtime();owner.shutdown_timeout=0;owner.start()
        try:
            with self.assertRaises(ValueError):owner(self.a,NOW,0)
            self.assertTrue(entered.wait(1))
            with self.assertRaisesRegex(RuntimeError,'graph retained safely'):owner.close()
            self.assertTrue(owner._thread.is_alive())
            with self.assertRaises(RuntimeError):owner(self.a,NOW,.05)
        finally:
            release.set();owner._thread.join(1)
            owner.close()
        self.assertFalse(owner._thread.is_alive())
        self.assertIsNone(owner._active)
        self.graphs[0].close.assert_called_once()

    @patch('room_native_config.load_offline_runtime')
    def test_slow_retirement_keeps_labelled_previous_room_without_second_graph(self, load):
        load.side_effect = self.load
        entered,release = threading.Event(),threading.Event()
        def delayed_close():
            entered.set()
            if not release.wait(2):raise RuntimeError('test release timeout')
        with self.runtime() as owner:
            owner.prime(self.a,NOW,0,timeout=1)
            self.graphs[0].close.side_effect = delayed_close
            try:
                previous=owner(self.b,NOW,.05)
                self.assertEqual(owner.presentation_state,'room-context-updating')
                self.assertTrue(np.all(previous==1))
                self.assertTrue(entered.wait(1))
                start = time.monotonic()
                source = RoomFrameSource(lambda:self.b,owner,
                    np.full((4,8,3),80,np.uint8),np.full((4,8,3),160,np.uint8),
                    width=8,height=4,now=lambda:NOW)
                image,state=source.frame(.1)
                self.assertEqual(state,'room-context-updating')
                self.assertFalse(np.all(image==80))
                self.assertLess(time.monotonic()-start,.2)
                self.assertEqual(load.call_count,1)
            finally:release.set()
            owner.prime(self.b,NOW,.15,timeout=1)
            self.assertEqual(load.call_count,2)
            image,state=source.frame(.2)
            self.assertEqual(state,'room')
            self.assertTrue(np.all(image==2))

    @patch('room_native_config.load_offline_runtime')
    def test_previous_frame_is_owned_and_new_requests_cannot_renew_its_deadline(self, load):
        load.side_effect=self.load
        instant=[0.]
        owner=self.runtime();owner._clock=lambda:instant[0]
        with owner:
            returned=owner.prime(self.a,NOW,0,timeout=1)
            returned[:]=99
            with owner._graph:
                old=owner(self.b,NOW,.05)
                self.assertTrue(np.all(old==1))
                self.assertFalse(old.flags.writeable)
                for elapsed in (-1,float('nan'),float('inf'),True):
                    with self.assertRaisesRegex(ValueError,'finite video phase'):
                        owner(self.b,NOW,elapsed)
                instant[0]=MAX_AGE/1000+1
                with self.assertRaisesRegex(ValueError,'expired'):
                    owner(self.b,NOW,.1)

    @patch('room_native_config.load_offline_runtime')
    def test_player_contexts_never_cache_audio_clock_dependent_pixels(self, load):
        load.side_effect=self.load
        with self.runtime([member(self.a,player=True),member(self.b,player=True)]) as owner:
            owner.prime(self.a,NOW,0,timeout=1)
            with owner._graph:
                with self.assertRaisesRegex(ValueError,'no valid previous'):
                    owner(self.b,NOW,.05)
            self.assertIsNone(owner._previous)

    @patch('room_native_config.load_offline_runtime')
    def test_render_failure_invalidates_previous_presentation(self, load):
        load.side_effect=self.load
        with self.runtime() as owner:
            owner.prime(self.a,NOW,0,timeout=1)
            self.graphs[0].side_effect=ValueError('bad renderer')
            with self.assertRaisesRegex(ValueError,'bad renderer'):owner(self.a,NOW,.05)
            self.assertIsNone(owner._previous)


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class ContextCatalogTests(unittest.TestCase):
    def setUp(self):
        self.fixture = runtime_fixtures.NativeRuntimeTests(methodName='runTest')
        self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.a = self.root/'a'; self.b = self.root/'b'
        self.a.mkdir(); self.b.mkdir()
        # Two deliberately tiny synthetic scenes from the SAME source. These
        # fixtures test admission/ownership, not the physical room's geometry.
        for directory in (self.a,self.b):
            for path in self.root.iterdir():
                if path.is_file(): shutil.copyfile(path,directory/path.name)
        self.write(self.a/'runtime.json', self.fixture.config())
        config_b = copy.deepcopy(self.fixture.config())
        for row in config_b['values']:
            if row['channel']=='panda.presence': row['value']='present'
        state_b = copy.deepcopy(self.fixture.snapshot)
        for row in state_b['records']:
            if row['channel']=='panda.presence': row['value']='present'
        geometry = response_key(state_b,NOW,'open')
        config_b['geometry_sha256'] = geometry
        reference = json.loads((self.b/'response.json').read_bytes())
        reference['geometry_sha256'] = geometry
        self.write(self.b/'response.json',reference)
        reference_sha = sha((self.b/'response.json').read_bytes())
        config_b['reference']['sha256'] = reference_sha
        motion = json.loads((self.b/'motion.json').read_bytes())
        motion.update(geometry_sha256=geometry, reference_response_sha256=reference_sha)
        self.write(self.b/'motion.json',motion)
        config_b['motion']['sha256'] = sha((self.b/'motion.json').read_bytes())
        self.write(self.b/'runtime.json',config_b)
        self.catalog = dict(schema=1,kind='ambient-room-native-offline-contexts',
            synthetic_fixture=True,scene_sha256=self.fixture.scene,initial=0,
            contexts=[dict(file=f'{name}/runtime.json',
                sha256=sha((self.root/name/'runtime.json').read_bytes())) for name in ('a','b')])
        self.path = self.root/'contexts.json'
        self.write(self.path,self.catalog)

    @staticmethod
    def write(path,value):path.write_text(json.dumps(value))

    def load(self):
        result = load_offline_runtime(self.path,native_executable=BINARY,
            max_asset_bytes=1024*1024,now=NOW,expected_size=(8,4))
        self.addCleanup(result[0].close)
        return result

    def test_lighting_player_member_keeps_audio_clock_requirement(self):
        # Inspection only: no tiny fixture is represented as a1080p runtime.
        child=json.loads((self.a/'runtime.json').read_bytes())
        child['lighting_player']=dict(file='lighting-player.json',sha256='b'*64)
        self.write(self.a/'runtime.json',child)
        self.catalog['contexts'][0]['sha256']=sha((self.a/'runtime.json').read_bytes())
        self.write(self.path,self.catalog)
        owner,_=load_offline_runtime(self.path,native_executable=BINARY,
            max_asset_bytes=1024*1024,now=NOW,expected_size=(1920,1080))
        self.addCleanup(owner.close)
        self.assertTrue(owner.has_prepared_player)

    def test_real_native_switch_shutdown_pixels_and_parameter_reuse(self):
        owner,state = self.load()
        self.assertIsNone(owner._active)
        with owner:
            first = owner.prime(state,NOW,0,timeout=1)
            np.testing.assert_array_equal(first,self.fixture.fixture.expected(0,'#ffffff'))
            old = owner._active
            state_b = copy.deepcopy(state)
            for row in state_b['records']:
                if row['channel']=='panda.presence':row['value']='present'
                if row['channel']=='lights.tall':row['value']='on'
            changed = owner.prime(state_b,NOW,.05,timeout=1)
            np.testing.assert_array_equal(changed,self.fixture.fixture.expected(1,'#ffffff'))
            self.assertIsNot(old,owner._active)
            self.assertEqual(old.motion._native.process.returncode,0)
            self.assertEqual(old.motion._reference._native.process.returncode,0)
            self.assertFalse(old.preparer._thread.is_alive())
            current = owner._active
            owner.prime(state_b,NOW,.1,timeout=1)
            self.assertIs(current,owner._active)
        self.assertEqual(current.motion._native.process.returncode,0)
        self.assertFalse(current.preparer._thread.is_alive())

    def test_real_native_previous_frame_survives_only_a_supported_pending_switch(self):
        owner,state=self.load()
        changed=copy.deepcopy(state)
        for row in changed['records']:
            if row['channel']=='panda.presence':row['value']='present'
        with owner:
            first=owner.prime(state,NOW,0,timeout=1)
            old=owner._active
            with owner._graph:
                previous=owner(changed,NOW,.05)
                np.testing.assert_array_equal(previous,first)
                self.assertFalse(previous.flags.writeable)
                self.assertEqual(owner.presentation_state,'room-context-updating')
                self.assertIs(owner._active,old)
            owner.prime(changed,NOW,.1,timeout=1)
            self.assertIsNot(owner._active,old)
            self.assertEqual(old.motion._native.process.returncode,0)
            unsupported=copy.deepcopy(changed)
            for row in unsupported['records']:
                if row['channel']=='riley.presence':row['value']='present'
            with self.assertRaisesRegex(ValueError,'no unique'):owner(unsupported,NOW,.15)
            self.assertIsNone(owner._previous)
        self.assertFalse(owner._thread.is_alive())

    def test_changed_member_refused_before_any_native_construction(self):
        with patch('room_native_config.MotionLightResponse') as native:
            (self.a/'runtime.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'configuration changed'):self.load()
            native.assert_not_called()

    def test_duplicate_geometry_and_cross_source_refused_before_workers(self):
        for change in ('duplicate','source'):
            config = copy.deepcopy(self.catalog)
            if change=='duplicate':config['contexts'][1]=copy.deepcopy(config['contexts'][0])
            else:config['scene_sha256']='f'*64
            self.write(self.path,config)
            with patch('room_native_config.MotionLightResponse') as native:
                with self.assertRaisesRegex(ValueError,'unique exact-source'):self.load()
                native.assert_not_called()

    def test_member_changed_after_catalog_inspection_rejected_on_activation(self):
        owner,state = self.load()
        (self.a/'runtime.json').write_text('{}')
        with owner, patch('room_native_config.MotionLightResponse') as native:
            with self.assertRaisesRegex(ValueError,'no unchanged automatic retry'):
                owner.prime(state,NOW,0,timeout=1)
            with self.assertRaisesRegex(ValueError,'no unchanged automatic retry'):owner(state,NOW,.05)
            native.assert_not_called()


if __name__ == '__main__':unittest.main()
