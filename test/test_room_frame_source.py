# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import datetime
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_compositor import render_plan
from room_frame_source import RoomFrameSource
from room_state import RoomState, VALUES, source

NOW = 1796900000000


def observation(channel='lights.tall', value='on'):
    stamp = datetime.datetime.fromtimestamp(NOW / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    return {'schema': 1, 'channel': channel, 'source': source(channel), 'value': value,
            'observed_at': stamp, 'expires_at': NOW + 90000}


class RoomFrameTests(unittest.TestCase):
    def setUp(self):
        self.clock = NOW
        self.image = np.full((2, 4, 3), 1, dtype=np.uint8)
        self.holding = np.full_like(self.image, 2)
        self.unavailable = np.full_like(self.image, 3)
        self.snapshot = {'schema': 1, 'records': [observation()]}
        self.calls = []

    def renderer(self, snapshot, now, elapsed):
        self.calls.append((copy.deepcopy(snapshot), now, elapsed))
        return self.image

    def adapter(self, snapshot=None, render=None):
        return RoomFrameSource(snapshot or (lambda: self.snapshot), render or self.renderer,
                               self.holding, self.unavailable, width=4, height=2,
                               now=lambda: self.clock)

    def test_all_eighteen_channels_reach_renderer_without_a_lamp_only_projection(self):
        self.snapshot['records'] = [observation(channel, 'unknown') for channel in VALUES]
        image, status = self.adapter().frame(.5)
        self.assertEqual(status, 'room')
        self.assertIs(image, self.image)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual({row['channel'] for row in self.calls[0][0]['records']}, set(VALUES))
        self.assertEqual(self.calls[0][2], .5)

    def test_updating_room_is_labelled_without_mutating_the_rendered_room(self):
        image = np.full((80,320,3), 91, np.uint8)
        def render(*unused):return image
        render.presentation_state = 'room-updating'
        provider=RoomFrameSource(lambda:self.snapshot,render,np.zeros_like(image),np.ones_like(image),
            width=320,height=80,now=lambda:self.clock)
        frame,state=provider.frame(0)
        self.assertEqual(state,'room-updating')
        self.assertTrue(np.all(image==91))
        np.testing.assert_array_equal(frame[36:],image[36:])
        self.assertFalse(np.array_equal(frame[:36,:264],image[:36,:264]))
        self.assertFalse(frame.flags.writeable)
        render.presentation_state='room'
        current,state=provider.frame(.05)
        self.assertEqual(state,'room')
        self.assertIs(current,image)

    def test_expired_updating_observation_cannot_keep_room_visible_as_fresh(self):
        def render(*unused):
            self.clock=NOW+90000
            return self.image
        render.presentation_state='room-updating'
        frame,state=self.adapter(render=render).frame(0)
        self.assertEqual(state,'unavailable')
        np.testing.assert_array_equal(frame,self.unavailable)

    def test_context_update_has_a_distinct_label_and_never_mutates_rendered_pixels(self):
        image=np.full((64,320,3),91,np.uint8)
        def render(*unused):return image
        render.presentation_state='room-context-updating'
        provider=RoomFrameSource(lambda:self.snapshot,render,image,image,width=320,height=64,now=lambda:self.clock)
        room,state=provider.frame(0)
        self.assertEqual(state,'room-context-updating')
        self.assertTrue(np.all(image==91))
        render.presentation_state='room-updating'
        lights,_=provider.frame(.05)
        self.assertFalse(np.array_equal(room[:36,:264],lights[:36,:264]))
        np.testing.assert_array_equal(room[36:],image[36:])

    def playback_adapter(self, render):
        return RoomFrameSource(lambda: self.snapshot, self.renderer, self.holding, self.unavailable,
            width=4, height=2, now=lambda: self.clock, render_with_playback=render)

    def test_playback_handoff_preserves_all_room_records_and_owned_metadata(self):
        from room_audio_clock_frames import AudioClockFrameSource
        from room_seasonal_audio import SeasonalAudioSource, RATE
        self.snapshot['records'] = [observation(channel, 'unknown') for channel in VALUES]
        audio = SeasonalAudioSource(np.zeros(RATE, np.int16), np.ones(RATE, np.int16), lambda: self.snapshot)
        audio.render()
        received = []
        def render(snapshot, now, elapsed, playback):
            received.append((snapshot, now, elapsed, playback.copy()))
            playback['tracks'].clear()
            return self.image
        provider = AudioClockFrameSource(self.playback_adapter(render), audio)
        image, state = provider.frame(0)
        self.assertIs(image, self.image)
        self.assertEqual(state, 'room')
        self.assertEqual({row['channel'] for row in received[0][0]['records']}, set(VALUES))
        self.assertEqual(received[0][3]['samplePosition'], 0)
        self.assertTrue(audio.playback(0)['tracks'])
        self.assertEqual(self.calls, [])

    def test_playback_renderer_failure_holds_and_late_expiry_remains_unavailable(self):
        playback = {'samplePosition': 0, 'sampleRate': 48000}
        def failure(*args):
            raise ValueError('private renderer detail must not be logged')
        image, state = self.playback_adapter(failure).frame_with_playback(0, playback)
        self.assertEqual(state, 'holding')
        np.testing.assert_array_equal(image, self.holding)
        def late(*args):
            self.clock += 90000
            return self.image
        image, state = self.playback_adapter(late).frame_with_playback(0, playback)
        self.assertEqual(state, 'unavailable')
        np.testing.assert_array_equal(image, self.unavailable)

    def test_playback_requires_explicit_renderer_and_exact_matching_sample(self):
        with self.assertRaises(ValueError):
            self.adapter().frame_with_playback(0, {'samplePosition': 0, 'sampleRate': 48000})
        provider = self.playback_adapter(lambda *args: self.image)
        for elapsed, position in ((0, 1), (.001, 48), (.05, 0)):
            with self.assertRaises(ValueError):
                provider.frame_with_playback(elapsed, {'samplePosition': position, 'sampleRate': 48000})

    def test_partial_unavailable_does_not_discard_valid_other_channels(self):
        self.snapshot['records'].append(observation('printers.a1', 'unavailable'))
        _, status = self.adapter().frame(0)
        self.assertEqual(status, 'room')
        plan = render_plan(self.calls[0][0], NOW)
        self.assertEqual(plan['lights']['tall'], 'on')
        self.assertEqual(plan['printers']['a1']['state'], 'unavailable')
        self.assertFalse(plan['printers']['a1']['moving'])

    def test_real_receiver_disconnect_and_recovery(self):
        state = RoomState(now=lambda: self.clock)
        state.connection(True)
        import json
        topic = 'dd/ambient-room/v1/lights/tall/state'
        self.assertTrue(state.accept(topic, json.dumps(observation()).encode()))
        adapter = self.adapter(snapshot=state.snapshot)
        self.assertEqual(adapter.frame(0)[1], 'room')
        state.connection(False)
        self.assertEqual(adapter.frame(.05)[1], 'unavailable')
        state.connection(True)
        self.assertEqual(adapter.frame(.1)[1], 'unavailable')
        self.assertTrue(state.accept(topic, json.dumps(observation()).encode()))
        self.assertEqual(adapter.frame(.15)[1], 'room')

    def test_expired_data_never_reaches_renderer(self):
        self.clock += 90000
        image, status = self.adapter().frame(0)
        self.assertEqual(status, 'unavailable')
        np.testing.assert_array_equal(image, self.unavailable)
        self.assertEqual(self.calls, [])

    def test_expired_channel_extras_are_removed_before_partial_room_render(self):
        printer = observation('printers.a1', 'printing')
        printer['progress'] = 40
        self.snapshot['records'].append(printer)
        # A newer valid lamp keeps the feed available after the printer expires.
        self.clock += 90000
        newer = observation()
        newer['observed_at'] = datetime.datetime.fromtimestamp(self.clock / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        newer['expires_at'] = self.clock + 90000
        self.snapshot['records'][0] = newer
        self.assertEqual(self.adapter().frame(0)[1], 'room')
        self.assertEqual([row['channel'] for row in self.calls[0][0]['records']], ['lights.tall'])

    def test_expiry_during_render_rejects_the_finished_image(self):
        def render(snapshot, now, elapsed):
            self.clock += 90000
            return self.image
        self.assertEqual(self.adapter(render=render).frame(0)[1], 'unavailable')

    def test_backward_or_invalid_clock_does_not_release_finished_image(self):
        for value in (NOW - 1, float('nan'), True):
            self.clock = NOW
            def render(snapshot, now, elapsed):
                self.clock = value
                return self.image
            self.assertEqual(self.adapter(render=render).frame(0)[1], 'unavailable')

    def test_malformed_duplicate_and_missing_data_fail_closed(self):
        for snapshot in (None, {}, {'schema': 1, 'records': []},
                         {'schema': 1, 'records': [observation(), observation()]},
                         {'schema': 1, 'records': [{**observation(), 'source': 'wrong'}]}):
            with self.subTest(snapshot=snapshot):
                self.snapshot = snapshot
                self.assertEqual(self.adapter().frame(0)[1], 'unavailable')
        self.assertEqual(self.calls, [])

    def test_failed_or_wrong_size_renderer_uses_holding_then_recovers(self):
        for bad in (None, np.zeros((1, 1, 3), np.uint8)):
            self.assertEqual(self.adapter(render=lambda *_: bad).frame(0)[1], 'holding')
        def fail(*_): raise RuntimeError('private exception must not escape')
        self.assertEqual(self.adapter(render=fail).frame(0)[1], 'holding')
        self.assertEqual(self.adapter().frame(.05)[1], 'room')

    def test_bad_snapshot_uses_unavailable_not_renderer_failure(self):
        def fail(): raise RuntimeError('private snapshot failure')
        self.assertEqual(self.adapter(snapshot=fail).frame(0)[1], 'unavailable')

    def test_fallbacks_are_owned_and_read_only(self):
        adapter = self.adapter(snapshot=lambda: {'schema': 1, 'records': []})
        self.unavailable.fill(99)
        frame, _ = adapter.frame(0)
        self.assertTrue((frame == 3).all())
        self.assertFalse(frame.flags.writeable)

    def test_invalid_fallbacks_or_elapsed_fail_before_render(self):
        with self.assertRaises(ValueError):
            RoomFrameSource(lambda: self.snapshot, self.renderer, self.image,
                            np.zeros((1, 1, 3), np.uint8), width=4, height=2)
        for elapsed in (-1, float('nan'), True):
            with self.assertRaises(ValueError): self.adapter().frame(elapsed)


if __name__ == '__main__': unittest.main()
