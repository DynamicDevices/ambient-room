# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Event-controlled native monitor handoff; not full-room/live acceptance."""
import os
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_room_monitor_light as fixtures
from room_monitor_prepare import MonitorLightingPreparer
from room_player_renderer import LightingPlayerRoomRenderer
from room_player_artwork import PreparedPlayerArtwork
from room_audio_clock_frames import AudioClockFrameSource
from room_frame_source import RoomFrameSource
import numpy as np

PLAYBACK = dict(status='playing', playing=True, levels=None,
    tracks=[dict(id='diagnostic', title='Original diagnostic artwork', durationSeconds=1)],
    index=0, elapsedSeconds=0, transitionTitle=None)


@unittest.skipUnless(os.environ.get('AMBIENT_NATIVE_COMPOSITOR'), 'native binary required')
class MonitorPreparationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MonitorLightAdmissionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.region = self.fixture.load()
        self.clock = [10.]
        self.worker = MonitorLightingPreparer(self.region, clock=lambda: self.clock[0]).start()
        self.addCleanup(self.worker.close)

    def request(self, state=None, now=fixtures.NOW, elapsed=0):
        return self.worker.request(state or self.fixture.snapshot, now, elapsed)

    def test_failed_thread_launch_closes_safely(self):
        worker = MonitorLightingPreparer(self.region)
        with patch('threading.Thread.start', side_effect=RuntimeError('cannot start thread')):
            with self.assertRaises(RuntimeError): worker.start()
        self.assertIsNone(worker._thread)
        worker.close()

    def test_native_preparation_is_owned_immutable_and_refresh_reuses_generation(self):
        version = self.request()
        prepared = self.worker.wait_current(2)
        self.assertIsNotNone(prepared)
        self.assertFalse(prepared.linear.flags.writeable)
        self.assertEqual(self.request(), version)
        self.assertIs(self.worker.selection(), prepared)
        self.assertEqual(self.region.stats['preparations'], 1)

    def test_inflight_old_state_cannot_publish_after_latest_request(self):
        entered, release = threading.Event(), threading.Event()
        original = self.region.prepare
        calls = []
        def delayed(state, now, elapsed):
            calls.append(threading.get_ident())
            if len(calls) == 1:
                entered.set()
                if not release.wait(2):
                    raise RuntimeError('test release missing')
            return original(state, now, elapsed)
        with patch.object(self.region, 'prepare', side_effect=delayed):
            try:
                self.request()
                self.assertTrue(entered.wait(2))
                self.assertIsNone(self.worker.selection())
                changed = self.fixture.state(**{'lights.tall': 'on'})
                self.request(changed)
                # The worker must own a detached observation.
                changed['records'].clear()
                release.set()
                prepared = self.worker.wait_current(2)
                self.assertIsNotNone(prepared)
                expected = self.fixture.state(**{'lights.tall': 'on'})
                self.assertEqual(prepared.weights, self.region._weights(expected, fixtures.NOW, 0).tobytes())
                self.assertTrue(all(identity != threading.get_ident() for identity in calls))
                self.assertEqual(len(calls), 2)
            finally:
                release.set()

    def test_invalid_phase_cancels_previously_ready_pixels(self):
        self.request()
        self.assertIsNotNone(self.worker.wait_current(2))
        with self.assertRaises(ValueError):
            self.request(elapsed=.05)
        self.assertIsNone(self.worker.selection())

    def test_expiry_requires_new_generation_and_recovery(self):
        version = self.request()
        self.assertIsNotNone(self.worker.wait_current(2))
        self.clock[0] += 1000
        self.assertIsNone(self.worker.selection())
        self.assertGreater(self.request(), version)
        self.assertIsNotNone(self.worker.wait_current(2))

    def test_failure_is_sanitised_and_same_state_is_not_retried(self):
        with patch.object(self.region, 'prepare', side_effect=RuntimeError('private path or secret')) as prepare:
            version = self.request()
            self.assertIsNone(self.worker.wait_current(2))
            self.assertEqual(self.worker.failure, 'monitor-preparation-failed')
            self.assertEqual(self.request(), version)
            self.assertIsNone(self.worker.selection())
            self.assertEqual(prepare.call_count, 1)

    def test_shutdown_timeout_preserves_region_until_worker_stops(self):
        entered, release = threading.Event(), threading.Event()
        original = self.region.prepare
        def delayed(*args):
            entered.set()
            if not release.wait(2):
                raise RuntimeError('test release missing')
            return original(*args)
        with patch.object(self.region, 'prepare', side_effect=delayed):
            try:
                self.request()
                self.assertTrue(entered.wait(2))
                with self.assertRaises(RuntimeError):
                    self.worker.close(timeout=0)
                self.assertFalse(self.region._closed)
                self.assertIsNone(self.worker.selection())
                release.set()
                self.worker.close()
            finally:
                release.set()

    def renderer(self, full):
        artwork = object.__new__(PreparedPlayerArtwork)
        artwork.texture = lambda *args, **kwargs: np.frombuffer(bytes(360*640*3), np.uint8).reshape(360, 640, 3)
        adapter = LightingPlayerRoomRenderer(full, self.region, artwork, allow_fixture=True,
            native_executable=os.environ['AMBIENT_NATIVE_COMPOSITOR'], clock=lambda: self.clock[0])
        self.addCleanup(adapter.close)
        adapter.prepare(self.fixture.snapshot, fixtures.NOW, 0, PLAYBACK)
        self.assertIsNotNone(adapter._preparer.wait_current(2))
        self.assertIsNotNone(adapter._artwork_preparer.wait_current(2))
        return adapter

    def test_room_handoff_changes_only_monitor_and_never_prepares_inline(self):
        base = np.full((1080, 1920, 3), 7, np.uint8)
        adapter = self.renderer(lambda *args: base)
        with patch.object(self.region, 'prepare', side_effect=AssertionError('inline preparation')), \
                patch.object(adapter._artwork, 'texture', side_effect=AssertionError('inline image read')):
            output = adapter(self.fixture.snapshot, fixtures.NOW, 0, PLAYBACK)
        self.assertFalse(output.flags.writeable)
        self.assertTrue(np.any(output[530:578, 468:542] != 7))
        restored = output.copy()
        restored[530:578, 468:542] = 7
        np.testing.assert_array_equal(restored, base)
        base[:] = 0
        self.assertEqual(output[0, 0, 0], 7)

    def test_room_handoff_rejects_expiry_during_full_composition(self):
        def full(*args):
            self.clock[0] += 1000
            return np.zeros((1080, 1920, 3), np.uint8)
        adapter = self.renderer(full)
        with self.assertRaisesRegex(ValueError, 'expired or superseded'):
            adapter(self.fixture.snapshot, fixtures.NOW, 0, PLAYBACK)

    def test_missing_playback_cancels_ready_artwork(self):
        adapter = self.renderer(lambda *args: np.zeros((1080, 1920, 3), np.uint8))
        with self.assertRaises(ValueError):
            adapter(self.fixture.snapshot, fixtures.NOW, 0, None)
        self.assertIsNone(adapter._artwork_preparer.selection())

    def test_writer_does_not_wait_for_pending_artwork(self):
        adapter = self.renderer(lambda *args: np.zeros((1080, 1920, 3), np.uint8))
        entered, release = threading.Event(), threading.Event()
        def delayed(*args, **kwargs):
            entered.set()
            if not release.wait(2): raise RuntimeError('missing test release')
            return np.frombuffer(bytes(360*640*3), np.uint8).reshape(360, 640, 3)
        changed = {**PLAYBACK, 'elapsedSeconds': 1}
        with patch.object(adapter._artwork, 'texture', side_effect=delayed):
            try:
                adapter.prepare(self.fixture.snapshot, fixtures.NOW, 0, changed)
                self.assertTrue(entered.wait(2))
                with patch.object(adapter._artwork_preparer, 'wait_current',
                                  side_effect=AssertionError('writer waited')):
                    with self.assertRaisesRegex(ValueError, 'no prepared artwork'):
                        adapter(self.fixture.snapshot, fixtures.NOW, 0, changed)
            finally:
                release.set()
                adapter._artwork_preparer.wait_current(2)

    def test_artwork_supersession_during_composition_rejects_output(self):
        def full(*args):
            adapter._artwork_preparer.request({**PLAYBACK, 'elapsedSeconds': 1})
            return np.zeros((1080, 1920, 3), np.uint8)
        adapter = self.renderer(full)
        with self.assertRaisesRegex(ValueError, 'expired or superseded'):
            adapter(self.fixture.snapshot, fixtures.NOW, 0, PLAYBACK)

    def clocked_room(self, adapter, metadata):
        frames = RoomFrameSource(lambda: self.fixture.snapshot, adapter._full,
            np.full((1080, 1920, 3), 5, np.uint8), np.zeros((1080, 1920, 3), np.uint8),
            now=lambda: fixtures.NOW, render_with_playback=adapter)
        audio = SimpleNamespace(sample_rate=48000, frame_samples=1024, position=4096,
            playback=lambda sample: {**metadata[0], 'samplePosition': sample, 'sampleRate': 48000})
        return AudioClockFrameSource(frames, audio), audio

    def test_audio_clock_room_holding_and_actual_metadata_recovery(self):
        adapter = self.renderer(lambda *args: np.full((1080, 1920, 3), 7, np.uint8))
        metadata = [PLAYBACK]
        provider, audio = self.clocked_room(adapter, metadata)
        output, state = provider.frame(0.)
        self.assertEqual(state, 'room')
        self.assertFalse(output.flags.writeable)
        self.assertEqual(audio.position, 4096)
        metadata[0] = {}  # Valid sample identity, missing artwork metadata.
        output, state = provider.frame(0.)
        self.assertEqual(state, 'holding')
        self.assertTrue(np.all(output == 5))
        self.assertIsNone(adapter._artwork_preparer.selection())
        metadata[0] = PLAYBACK
        adapter.prepare(self.fixture.snapshot, fixtures.NOW, 0., PLAYBACK)
        self.assertIsNotNone(adapter._artwork_preparer.wait_current(2))
        self.assertEqual(provider.frame(0.)[1], 'room')
        self.assertEqual(audio.position, 4096)

    def test_audio_clock_does_not_alias_unqualified_monitor_phase(self):
        adapter = self.renderer(lambda *args: np.zeros((1080, 1920, 3), np.uint8))
        provider, audio = self.clocked_room(adapter, [PLAYBACK])
        # A later audio/video sample cannot silently reuse the phase0 monitor.
        self.assertEqual(provider.frame(.05)[1], 'holding')
        self.assertEqual(audio.position, 4096)


if __name__ == '__main__':
    unittest.main()
