# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Real monitor workers/native children with a stub full-room graph.

Ownership/admission tests only, not a qualified moving full-room workload.
"""
import os
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import wave
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
import test_room_monitor_light as fixtures
from room_motion_lighting import MotionLightResponse
from room_native_runtime import NativeRoomRenderer, LightingPlayerParts
from room_player_artwork import PreparedPlayerArtwork
from room_frame_source import RoomFrameSource
from room_state import MAX_AGE

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')
PLAYBACK = dict(status='playing', playing=True, levels=None,
    tracks=[dict(id='diagnostic', title='Original diagnostic artwork', durationSeconds=2)],
    index=0, elapsedSeconds=0, transitionTitle=None)


@unittest.skipUnless(BINARY, 'native binary required')
class NativeLightingPlayerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MonitorLightAdmissionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.region = self.fixture.load()
        self.artwork = object.__new__(PreparedPlayerArtwork)
        self.artwork.texture = lambda *args, **kwargs: np.frombuffer(bytes(360*640*3), np.uint8).reshape(360, 640, 3)
        self.artwork.close = Mock()
        self.parts = LightingPlayerParts(self.region, self.artwork)
        # Deliberately stub the full-room graph; real native base-graph tests
        # live in test_room_native_runtime. Do not claim these stub pixels prove it.
        self.motion = object.__new__(MotionLightResponse)
        self.motion.backend = 'rust'
        self.motion._external_preparation = False
        self.motion.synthetic_fixture = True
        self.motion.width, self.motion.height = 1920, 1080
        self.motion.payload_peak_bytes = 1024
        self.motion._native = SimpleNamespace(process=SimpleNamespace(args=[BINARY], poll=lambda: None))
        self.motion._reference = SimpleNamespace(backend='rust', scene_sha256=self.fixture.scene,
            geometry_sha256=self.fixture.geometry, _executable=BINARY)
        self.motion.detach_lighting_preparation = Mock(return_value=object())
        self.motion.close = Mock()
        self.base_worker = SimpleNamespace(start=Mock(), close=Mock(),
            selection=Mock(return_value=SimpleNamespace(requested=None)))
        self.base_image = np.full((1080, 1920, 3), 7, np.uint8)
        self.base_renderer = Mock(spec=['presentation_state', '__call__'], return_value=self.base_image)
        self.base_renderer.presentation_state = 'room'

    def runtime(self, **changes):
        options = dict(expected_scene=self.fixture.scene, wardrobe_pose='open', native_executable=BINARY,
            max_asset_bytes=256*1024*1024, lighting_player=self.parts, allow_fixture=True,
            clock=lambda: 10.)
        with patch('room_native_runtime.LatestLightingPreparer', return_value=self.base_worker), \
             patch('room_native_runtime.MotionFrameRenderer', return_value=self.base_renderer):
            result = NativeRoomRenderer(self.motion, **{**options, **changes})
        self.addCleanup(result.close)
        return result

    def test_graph_owns_monitor_start_prime_pixels_and_stop_before_provider_close(self):
        runtime = self.runtime()
        self.assertIsNone(runtime.player._preparer._thread)
        self.assertIsNone(runtime.player._artwork_preparer._thread)
        with self.assertRaises(RuntimeError):
            runtime.render_with_playback(self.fixture.snapshot, fixtures.NOW, 0., PLAYBACK)
        runtime.start()
        output = runtime.prime_with_playback(self.fixture.snapshot, fixtures.NOW, 0., PLAYBACK, timeout=2)
        self.assertFalse(output.flags.writeable)
        self.assertTrue(np.any(output[530:578, 468:542] != 7))
        outside = output.copy();outside[530:578, 468:542] = 7
        np.testing.assert_array_equal(outside, self.base_image)
        def closed():
            self.assertFalse(runtime.player._preparer._thread.is_alive())
            self.assertFalse(runtime.player._artwork_preparer._thread.is_alive())
            self.assertFalse(self.region._closed)
        self.artwork.close.side_effect = closed
        runtime.close()
        self.artwork.close.assert_called_once()
        self.motion.close.assert_called_once()
        self.assertTrue(self.region._closed)
        for component in (self.region._sum, self.region._native, self.region._projector._native):
            self.assertEqual(component.process.returncode, 0)
        with self.assertRaises(RuntimeError): runtime.start()

    def test_source_geometry_pose_fixture_and_camera_must_match_before_ownership(self):
        for options in ({'expected_scene': 'a'*64}, {'wardrobe_pose': 'closed'}, {'allow_fixture': False}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.runtime(**options)
        self.motion._reference.geometry_sha256 = 'a'*64
        with self.assertRaises(ValueError): self.runtime()
        self.motion._reference.geometry_sha256 = self.fixture.geometry
        self.motion.width = 8
        with self.assertRaises(ValueError): self.runtime()
        self.artwork.close.assert_not_called()
        self.motion.close.assert_not_called()
        self.assertFalse(self.region._closed)

    def test_unknown_phase_stays_unsupported_and_old_player_cannot_be_combined(self):
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            self.runtime(player=object())
        runtime = self.runtime().start()
        runtime.prime_with_playback(self.fixture.snapshot, fixtures.NOW, 0., PLAYBACK, timeout=2)
        with self.assertRaisesRegex(ValueError, 'this phase'):
            runtime.render_with_playback(self.fixture.snapshot, fixtures.NOW, .05, PLAYBACK)

    def test_updating_base_does_not_pass_startup_prime(self):
        runtime = self.runtime().start()
        self.base_renderer.presentation_state = 'room-updating'
        with self.assertRaisesRegex(ValueError, 'current lighting was not ready'):
            runtime.prime(self.fixture.snapshot, fixtures.NOW, 0., timeout=0.)

    def test_prefetched_timer_key_is_current_without_a_writer_wait(self):
        # Component handoff only: the separate AudioClockFrameSource owns
        # sample/room-time alignment; this frozen fixture admits phase zero.
        runtime=self.runtime().start()
        runtime.prime_with_playback(self.fixture.snapshot,fixtures.NOW,0.,PLAYBACK,timeout=2)
        cached=runtime.player._artwork_preparer._prefetched
        self.assertIsNotNone(cached)
        with patch.object(runtime.player._artwork_preparer,'wait_current',side_effect=AssertionError('writer waited')):
            runtime.render_with_playback(self.fixture.snapshot,fixtures.NOW,0.,{**PLAYBACK,'elapsedSeconds':1})
        self.assertEqual(runtime.presentation_state,'room')
        self.assertIs(runtime.player._artwork_preparer.selection().texture,cached.texture)

    def test_smoke_pcm_startup_primes_actual_async_monitor_before_frame_zero(self):
        # Actual monitor workers/native region, stub base graph as above. This
        # startup regression is not full-room scene or encoded-clip acceptance.
        path = Path(__file__).parents[1]/'scripts/smoke-room-video.py'
        spec = importlib.util.spec_from_file_location('smoke_startup_regression',path)
        smoke = importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
        runtime = self.runtime().start()
        with tempfile.TemporaryDirectory() as value:
            directory = Path(value)
            wav = directory/'playlist.wav'
            with wave.open(str(wav),'wb') as audio:
                audio.setparams((2,2,48000,0,'NONE','not compressed'))
                audio.writeframes(b'\x01\x00\x02\x00'*96000)
            manifest = dict(schema=1,sampleRate=48000,channels=2,frames=96000,
                            wavSha256=hashlib.sha256(wav.read_bytes()).hexdigest(),
                            tracks=[dict(id='track',title='Test',startFrame=0,frames=96000)])
            (directory/'playlist.json').write_text(json.dumps(manifest))
            output = smoke.prime_player(runtime,self.fixture.snapshot,fixtures.NOW,0.,
                                        (directory,directory),2)
        self.assertEqual(runtime.presentation_state,'room')
        self.assertTrue(np.any(output[530:578,468:542] != 7))
        self.assertIsNotNone(runtime.player._artwork_preparer.selection())
        self.assertIsNotNone(runtime.player._artwork_preparer._prefetched)

    def test_valid_monitor_lighting_change_keeps_moving_room_without_holding(self):
        playback={**PLAYBACK,'samplePosition':0,'sampleRate':48000}
        runtime = self.runtime().start()
        first = runtime.prime_with_playback(self.fixture.snapshot, fixtures.NOW, 0., PLAYBACK, timeout=2)
        changed = self.fixture.state(**{'lights.tall': 'on'})
        entered, release = threading.Event(), threading.Event()
        original = self.region.prepare
        def delayed(*args):
            entered.set()
            if not release.wait(2):raise RuntimeError('missing test release')
            return original(*args)
        fallback = np.zeros_like(first)
        frames = RoomFrameSource(lambda: changed, runtime, fallback, fallback,
            now=lambda: fixtures.NOW, render_with_playback=runtime.render_with_playback)
        self.base_renderer.return_value = np.full_like(self.base_image, 19)
        with patch.object(self.region, 'prepare', side_effect=delayed):
            try:
                image,state=frames.frame_with_playback(0.,playback)
                self.assertEqual(state,'room-updating')
                np.testing.assert_array_equal(image[530:578,468:542],first[530:578,468:542])
                # Light and timer change together: no stale clock text may be
                # substituted while old valid lighting is retained.
                image=runtime.render_with_playback(changed,fixtures.NOW,0.,{**PLAYBACK,'elapsedSeconds':1})
                state=runtime.presentation_state
                self.assertTrue(entered.wait(2))
                self.assertEqual(state, 'room-updating')
                self.assertEqual(int(image[100,100,0]),19,'The room must keep moving, not repeat the last frame')
                self.assertEqual(runtime.player._retained[2],runtime.player._artwork_preparer.selection().key[0])
            finally:release.set()
        self.assertIsNotNone(runtime.player._preparer.wait_current(2))
        self.assertIsNotNone(runtime.player._artwork_preparer.wait_current(2))
        runtime.render_with_playback(changed,fixtures.NOW,0.,{**PLAYBACK,'elapsedSeconds':1})
        state=runtime.presentation_state
        self.assertEqual(state,'room')
        retained=runtime.player._retained[1]
        self.assertEqual(next(row['value'] for row in retained['records'] if row['channel']=='lights.tall'),'on')

    def test_retained_monitor_does_not_bypass_invalid_phase_context_or_lamps(self):
        runtime = self.runtime().start()
        cases=[(self.fixture.snapshot,.05),
               (self.fixture.state(**{'wardrobe.door':'closed'}),0.),
               (self.fixture.state(**{'lights.tall':'unknown'}),0.)]
        for state,elapsed in cases:
            runtime.prime_with_playback(self.fixture.snapshot,fixtures.NOW,0.,PLAYBACK,timeout=2)
            self.assertIsNotNone(runtime.player._retained)
            with self.subTest(elapsed=elapsed,state=state),self.assertRaises(ValueError):
                runtime.render_with_playback(state,fixtures.NOW,elapsed,PLAYBACK)
            self.assertIsNone(runtime.player._retained)

    def test_monitor_failure_invalidates_retained_patch(self):
        runtime = self.runtime().start()
        runtime.prime_with_playback(self.fixture.snapshot,fixtures.NOW,0.,PLAYBACK,timeout=2)
        changed=self.fixture.state(**{'lights.tall':'on'})
        with patch.object(self.region,'prepare',side_effect=ValueError('failed native preparation')):
            # The worker may finish on either side of this first frame call.
            try:runtime.render_with_playback(changed,fixtures.NOW,0.,PLAYBACK)
            except ValueError:pass
            self.assertIsNone(runtime.player._preparer.wait_current(2))
            self.assertIsNotNone(runtime.player._preparer.failure)
            with self.assertRaisesRegex(ValueError,'preparation failed'):
                runtime.render_with_playback(changed,fixtures.NOW,0.,PLAYBACK)
            self.assertIsNone(runtime.player._retained)

    def test_old_monitor_observations_cannot_borrow_new_observation_expiry(self):
        runtime=self.runtime().start()
        previous=self.fixture.state()
        for row in previous['records']:
            row['observed_at']=datetime.fromtimestamp((fixtures.NOW+100-MAX_AGE)/1000,
                timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
            row['expires_at']=fixtures.NOW+100
        runtime.prime_with_playback(previous,fixtures.NOW,0.,PLAYBACK,timeout=2)
        changed=self.fixture.state(**{'lights.tall':'on'})
        entered,release=threading.Event(),threading.Event()
        original=self.region.prepare
        def delayed(*args):
            entered.set()
            if not release.wait(2):raise RuntimeError('missing test release')
            return original(*args)
        with patch.object(self.region,'prepare',side_effect=delayed):
            try:
                with self.assertRaises(ValueError):
                    runtime.render_with_playback(changed,fixtures.NOW+200,0.,PLAYBACK)
                self.assertTrue(entered.wait(2))
                self.assertIsNone(runtime.player._retained)
            finally:release.set()

    def test_retained_patch_expiring_during_composition_is_refused(self):
        runtime=self.runtime().start()
        clock=[10.];runtime.player._clock=lambda:clock[0]
        first=runtime.prime_with_playback(self.fixture.snapshot,fixtures.NOW,0.,PLAYBACK,timeout=2)
        entered,release=threading.Event(),threading.Event()
        original=self.region.prepare
        def delayed(*args):
            entered.set()
            if not release.wait(2):raise RuntimeError('missing test release')
            return original(*args)
        def moving_room(*args):
            clock[0]+=1000
            return self.base_image
        self.base_renderer.side_effect=moving_room
        changed=self.fixture.state(**{'lights.tall':'on'})
        fallback=np.zeros_like(first)
        frames=RoomFrameSource(lambda:changed,runtime,fallback,fallback,
            now=lambda:fixtures.NOW,render_with_playback=runtime.render_with_playback)
        with patch.object(self.region,'prepare',side_effect=delayed):
            try:
                _,state=frames.frame_with_playback(0.,{**PLAYBACK,'samplePosition':0,'sampleRate':48000})
                self.assertTrue(entered.wait(2))
                self.assertEqual(state,'holding')
                self.assertIsNone(runtime.player._retained)
            finally:release.set()

    def test_timed_out_monitor_worker_retains_all_graph_resources(self):
        runtime = self.runtime(shutdown_timeout=0.).start()
        runtime.prime_with_playback(self.fixture.snapshot, fixtures.NOW, 0., PLAYBACK, timeout=2)
        entered, release = threading.Event(), threading.Event()
        def read(*args, **kwargs):
            entered.set()
            if not release.wait(2): raise RuntimeError('missing test release')
            return np.frombuffer(bytes(360*640*3), np.uint8).reshape(360, 640, 3)
        self.artwork.texture = read
        try:
            with self.assertRaises(ValueError):
                runtime.render_with_playback(self.fixture.snapshot, fixtures.NOW, 0.,
                                             {**PLAYBACK, 'elapsedSeconds': 1,
                                              'transitionTitle':'A different actual transition'})
            self.assertTrue(entered.wait(2))
            with self.assertRaisesRegex(RuntimeError, 'pipes retained safely'): runtime.close()
            self.artwork.close.assert_not_called()
            self.motion.close.assert_not_called()
            self.assertFalse(self.region._closed)
        finally:
            release.set()
            runtime.shutdown_timeout = 2.
            runtime.close()

    def test_combined_admission_accounts_for_monitor_working_arrays(self):
        with self.assertRaisesRegex(ValueError, 'payload exceeds'):
            self.runtime(max_asset_bytes=1024)
        self.artwork.close.assert_called_once()
        self.motion.close.assert_called_once()
        self.assertTrue(self.region._closed)

    def test_partial_monitor_start_failure_cleans_owned_graph(self):
        runtime = self.runtime()
        with patch.object(runtime.player._artwork_preparer, 'start', side_effect=RuntimeError('startup')):
            with self.assertRaisesRegex(RuntimeError, 'startup'): runtime.start()
        self.assertFalse(runtime.player._preparer._thread.is_alive())
        self.artwork.close.assert_called_once()
        self.motion.close.assert_called_once()
        self.assertTrue(self.region._closed)


if __name__ == '__main__': unittest.main()
