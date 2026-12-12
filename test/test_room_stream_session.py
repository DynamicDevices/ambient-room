# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Application lifecycle tests with fake writer/observer, not live qualification."""
import datetime
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_mqtt import RoomSubscriber
from room_state import RoomState, TOPICS, VALUES, source
from room_stream_session import RoomStreamSession

NOW = 1796980000000


def snapshot():
    stamp = datetime.datetime.fromtimestamp(NOW / 1000, datetime.timezone.utc).isoformat(
        timespec='milliseconds').replace('+00:00', 'Z')
    return {'schema': 1, 'records': [dict(schema=1, channel=channel,
        source=source(channel), value='unknown', observed_at=stamp, expires_at=NOW + 90000)
        for channel in VALUES]}


class Observer:
    def __init__(self):
        self.started = self.closed = 0
        self.fail_start = False
        self.value = snapshot()

    def start(self):
        self.started += 1
        if self.fail_start:
            raise RuntimeError('synthetic startup failure')

    def close(self):
        self.closed += 1

    def snapshot(self):
        return self.value


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.observer = Observer()
        self.rendered = []
        self.image = np.zeros((1080, 1920, 3), dtype=np.uint8)
        self.holding = np.full_like(self.image, 80)
        self.unavailable = np.full_like(self.image, 160)
        self.calls = []
        def encode(*args, **options):
            self.calls.append((args, options))
            frame, state = options['frame_source'].frame(0.)
            return {'state': state, 'pixel': int(frame[0, 0, 0])}
        self.writer = SimpleNamespace(encode_twin=encode)

    def render(self, room, observed, seconds):
        self.rendered.append((room, observed, seconds))
        return self.image

    def session(self, **options):
        return RoomStreamSession(self.observer, self.render, self.holding, self.unavailable,
                                 now=lambda: NOW, wall_time=lambda: 100., **options)

    def run_session(self, session=None, **options):
        return (session or self.session()).run(self.writer, 'original-aac', 'private-target',
                                               200., seconds=1., **options)

    def test_all_eighteen_observations_reach_one_renderer_and_one_writer(self):
        self.assertEqual(self.run_session(), {'state': 'room', 'pixel': 0})
        self.assertEqual((self.observer.started, self.observer.closed), (1, 1))
        self.assertEqual(len(self.calls), 1)
        args, options = self.calls[0]
        self.assertEqual(args, ('original-aac', None, 'private-target', 200., None))
        self.assertIsNone(options['audio_source'])  # Original AAC packet-copy path.
        self.assertFalse(options['network'])
        self.assertTrue(options['paced'])
        self.assertEqual((options['width'], options['height']), (1920, 1080))
        room, now, seconds = self.rendered[0]
        self.assertEqual({row['channel'] for row in room['records']}, set(VALUES))
        self.assertTrue(all(row['value'] == 'unknown' for row in room['records']))
        self.assertEqual((now, seconds), (NOW, 0.))

    def test_unsupported_renderer_context_is_holding_not_a_fixed_room(self):
        def refuse(*_):
            raise ValueError('no prepared assets for this context')
        session = RoomStreamSession(self.observer, refuse, self.holding, self.unavailable,
                                    now=lambda: NOW, wall_time=lambda: 100.)
        self.assertEqual(self.run_session(session), {'state': 'holding', 'pixel': 80})
        self.assertEqual(self.observer.closed, 1)

    def test_disconnected_feed_is_unavailable_not_simulated_observations(self):
        self.observer.value = {'schema': 1, 'records': []}
        self.assertEqual(self.run_session(), {'state': 'unavailable', 'pixel': 160})
        self.assertEqual(self.rendered, [])

    def test_partial_observer_start_is_closed_without_starting_writer(self):
        self.observer.fail_start = True
        with self.assertRaises(RuntimeError):
            self.run_session()
        self.assertEqual((self.observer.started, self.observer.closed), (1, 1))
        self.assertEqual(self.calls, [])

    def test_failed_writer_is_closed_and_never_implicitly_restarted(self):
        session = self.session()
        def fail(*args, **options):
            self.calls.append((args, options))
            raise RuntimeError('synthetic writer failure')
        self.writer.encode_twin = fail
        with self.assertRaises(RuntimeError):
            self.run_session(session)
        with self.assertRaisesRegex(ValueError, 'already used'):
            self.run_session(session)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual((self.observer.started, self.observer.closed), (1, 1))

    def test_expired_deadline_does_not_connect(self):
        with self.assertRaises(ValueError):
            self.session().run(self.writer, 'media', 'target', 99.)
        self.assertEqual((self.observer.started, self.observer.closed), (0, 0))

    def test_deadline_is_rechecked_after_start_before_encoder(self):
        clock = iter((100., 201.))
        session = RoomStreamSession(self.observer, self.render, self.holding, self.unavailable,
                                    now=lambda: NOW, wall_time=lambda: next(clock))
        with self.assertRaisesRegex(ValueError, 'during observer startup'):
            self.run_session(session)
        self.assertEqual((self.observer.started, self.observer.closed), (1, 1))
        self.assertEqual(self.calls, [])

    def test_monitor_uses_samples_actually_produced_by_the_single_audio_source(self):
        received = []
        def render_with_playback(room, now, seconds, playback):
            received.append((seconds, playback['samplePosition']))
            return self.image
        session = self.session(everyday=np.zeros(48000, dtype=np.int16),
            christmas=np.ones(48000, dtype=np.int16), render_with_playback=render_with_playback)
        def encode(*args, **options):
            self.calls.append((args, options))
            audio = options['audio_source']
            for index in range(2):
                while audio.position <= index * 2400:
                    audio.render()
                self.assertEqual(options['frame_source'].frame(index / 20)[1], 'room')
            return {'frames': 2}
        self.writer.encode_twin = encode
        self.assertEqual(self.run_session(session), {'frames': 2})
        self.assertEqual(received, [(0., 0), (.05, 2400)])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.observer.closed, 1)

    def test_missing_seasonal_pair_or_produced_clock_is_rejected_before_connection(self):
        with self.assertRaises(ValueError):
            self.session(everyday=np.zeros(48000, dtype=np.int16))
        with self.assertRaises(ValueError):
            self.session(render_with_playback=lambda *_: self.image)
        self.assertEqual(self.observer.started, 0)

    def real_observer(self):
        self.client = Mock()
        self.client.subscribe.return_value = (0, 42)
        self.clock = NOW
        self.observer = RoomSubscriber(host='broker.example.invalid', username='ambient_test',
            password='x' * 32, client=self.client,
            state=RoomState(now=lambda: self.clock, monotonic=lambda: self.clock / 1000))
        return RoomStreamSession(self.observer, self.render, self.holding, self.unavailable,
                                 now=lambda: self.clock, wall_time=lambda: 100.)

    def subscribe(self, qos=None):
        self.client.on_connect(self.client, None, {}, 0)
        self.client.on_subscribe(self.client, None, 42, [1] * 18 if qos is None else qos)

    def publish_observations(self):
        # Synthetic transport callbacks only; never publish to a real broker.
        for row in snapshot()['records']:
            self.client.on_message(self.client, None, SimpleNamespace(
                topic=TOPICS[row['channel']], payload=json.dumps(row).encode()))

    def test_real_subscriber_state_reaches_session_then_disconnects_expires_and_recovers(self):
        session = self.real_observer()
        def encode(*args, **options):
            self.calls.append((args, options))
            frames = options['frame_source']
            self.assertEqual(frames.frame(0)[1], 'unavailable')
            self.subscribe()
            self.publish_observations()
            self.assertEqual(frames.frame(.05)[1], 'room')
            self.assertEqual(len(self.rendered[-1][0]['records']), 18)
            self.assertTrue(all(row['value'] == 'unknown'
                for row in self.rendered[-1][0]['records']))
            self.client.on_disconnect(self.client, None, 1)
            self.assertEqual(frames.frame(.1)[1], 'unavailable')
            self.subscribe()
            self.assertEqual(frames.frame(.15)[1], 'unavailable')
            self.publish_observations()
            self.assertEqual(frames.frame(.2)[1], 'room')
            self.clock += 90001
            self.assertEqual(frames.frame(.25)[1], 'unavailable')
            return {'frames': 6}
        self.writer.encode_twin = encode
        self.assertEqual(self.run_session(session), {'frames': 6})
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.client.subscribe.call_count, 2)
        self.client.subscribe.assert_called_with([(topic, 1) for topic in TOPICS.values()])
        self.client.publish.assert_not_called()
        self.client.disconnect.assert_called_once()
        self.client.loop_stop.assert_called_once()
        self.assertEqual(self.observer.snapshot()['records'], [])

    def test_real_subscriber_denied_subscription_does_not_render_received_records(self):
        session = self.real_observer()
        def encode(*args, **options):
            self.subscribe([1] * 17 + [128])
            self.publish_observations()
            self.assertEqual(options['frame_source'].frame(0)[1], 'unavailable')
        self.writer.encode_twin = encode
        self.run_session(session)
        self.assertEqual(self.rendered, [])
        self.client.loop_stop.assert_called_once()

    def test_real_subscriber_independent_values_and_unrelated_topic_rejection(self):
        session = self.real_observer()
        expected = {'lights.tall': 'off', 'lights.small': 'on',
            'monitors.soldering': 'music', 'printers.a1': 'printing',
            'cheerlights.color': '#3377aa', 'heating.temperature': 19.5}
        def encode(*args, **options):
            self.subscribe()
            for row in snapshot()['records']:
                row['value'] = expected.get(row['channel'], 'unknown')
                if row['channel'] == 'printers.a1':
                    row['progress'] = 42
                if row['channel'] == 'heating.temperature':
                    row['unit'] = 'C'
                self.client.on_message(self.client, None, SimpleNamespace(
                    topic=TOPICS[row['channel']], payload=json.dumps(row).encode()))
            rogue = dict(snapshot()['records'][0], value='on')
            self.client.on_message(self.client, None, SimpleNamespace(
                topic='unrelated/room/state', payload=json.dumps(rogue).encode()))
            self.assertEqual(options['frame_source'].frame(0)[1], 'room')
            records = {row['channel']: row for row in self.rendered[-1][0]['records']}
            for channel, value in expected.items():
                self.assertEqual(records[channel]['value'], value)
            self.assertEqual(records['printers.a1']['progress'], 42)
            self.assertEqual(records['heating.temperature']['unit'], 'C')
        self.writer.encode_twin = encode
        self.run_session(session)
        self.client.publish.assert_not_called()

    def test_real_subscriber_partial_start_failure_cleans_once_without_writer(self):
        session = self.real_observer()
        self.client.loop_start.side_effect = RuntimeError('synthetic thread failure')
        with self.assertRaisesRegex(RuntimeError, 'synthetic thread failure'):
            self.run_session(session)
        self.assertEqual(self.calls, [])
        self.client.disconnect.assert_called_once()
        self.client.loop_stop.assert_called_once()
        self.assertFalse(self.observer.running)


if __name__ == '__main__':
    unittest.main()
