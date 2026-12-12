# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Real monitor workers/native children with a stub full-room graph.

Ownership/admission tests only, not a qualified moving full-room workload.
"""
import os
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
import test_room_monitor_light as fixtures
from room_motion_lighting import MotionLightResponse
from room_native_runtime import NativeRoomRenderer, LightingPlayerParts
from room_player_artwork import PreparedPlayerArtwork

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
                                             {**PLAYBACK, 'elapsedSeconds': 1})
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
