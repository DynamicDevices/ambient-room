# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
import json
from pathlib import Path
import sys
import unittest

import jinja2

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts/guest'))
from ha_room_publisher import build_publisher, build_persistent_lamp_publisher, CHANNELS
from lamp_state import LampState
from room_state import record, RoomState, TOPICS


class PersistentPublisherTests(unittest.TestCase):
    def setUp(self):
        self.binding = {'entity_id': 'light.example', 'confirmed': True}
        self.now = datetime.datetime(2035, 6, 1, tzinfo=datetime.timezone.utc)
        self.state = 'on'
        self.env = jinja2.Environment(undefined=jinja2.StrictUndefined)
        self.env.filters['to_json'] = lambda value: json.dumps(value, allow_nan=False)
        self.env.globals.update(states=lambda _: self.state, utcnow=lambda: self.now,
            as_timestamp=lambda value: datetime.datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp())

    def test_permanent_mode_is_explicit_not_a_missing_deadline(self):
        with self.assertRaises(ValueError):
            build_publisher({})
        with self.assertRaises(ValueError):
            build_publisher({}, '2030-01-01T00:00:00Z', persistent=True)
        for value in (1, 'yes', None):
            with self.assertRaises(ValueError):
                build_publisher({}, persistent=value)

    def test_full_room_has_no_calendar_cutoff_and_only_allowed_publications(self):
        config = build_publisher({'lights.tall': self.binding}, persistent=True)
        self.assertEqual(config['conditions'], [])
        self.assertEqual(len(config['actions']), len(CHANNELS))
        self.assertEqual({x['data']['topic'] for x in config['actions']},
                         set(TOPICS.values()) - {TOPICS['cheerlights.color']})
        self.assertTrue(all(x['action'] == 'mqtt.publish' for x in config['actions']))
        self.assertNotIn('2030', json.dumps(config))
        self.assertEqual((config['mode'], config['max']), ('queued', 2))

    def test_continuous_records_still_expire_and_refresh_from_current_state(self):
        config = build_publisher({'lights.tall': self.binding}, persistent=True)
        payload = next(x['data']['payload'] for x in config['actions']
                       if x['data']['topic'] == TOPICS['lights.tall'])
        for state in ('on', 'off', 'unknown', 'unavailable'):
            self.state = state
            data = json.loads(self.env.from_string(payload).render())
            instant = self.now.timestamp() * 1000
            self.assertTrue(record(data, instant))
            self.assertEqual(data['value'], state)
            self.assertEqual(data['expires_at'], instant + 90000)
            clock = [instant]
            receiver = RoomState(now=lambda: clock[0], monotonic=lambda: clock[0] / 1000)
            receiver.connection(True)
            wire = json.dumps(data).encode()
            self.assertTrue(receiver.accept(TOPICS['lights.tall'], wire))
            self.assertEqual(receiver.effective()['lights.tall']['value'], state)
            clock[0] += 90001
            self.assertEqual(receiver.effective()['lights.tall']['value'], 'unknown')
            self.assertFalse(receiver.accept(TOPICS['lights.tall'], wire))
            self.now += datetime.timedelta(seconds=30)

    def test_lamp_candidate_is_compatible_but_not_immortal_retained_state(self):
        config = build_persistent_lamp_publisher(self.binding)
        self.assertEqual(config['id'], 'ambient_room_tall_lamp_state_v1')
        self.assertEqual(config['conditions'], [])
        self.assertEqual(len(config['actions']), 1)
        action = config['actions'][0]
        self.assertEqual(action['action'], 'mqtt.publish')
        self.assertEqual(action['data']['topic'], TOPICS['lights.tall'])
        self.assertEqual((action['data']['qos'], action['data']['retain']), (1, True))
        clock = [self.now.timestamp()]
        observed = LampState(now=lambda: clock[0], monotonic=lambda: clock[0])
        observed.connection(True)
        payload = self.env.from_string(action['data']['payload'])
        self.assertTrue(observed.accept(payload.render().encode()))
        self.assertEqual(observed.snapshot(), 'on')
        clock[0] += 91
        self.assertEqual(observed.snapshot(), 'unknown')
        self.now += datetime.timedelta(seconds=91)
        self.state = 'off'
        self.assertTrue(observed.accept(payload.render().encode()))
        self.assertEqual(observed.snapshot(), 'off')

    def test_lamp_invalid_source_values_are_unknown_not_off(self):
        config = build_persistent_lamp_publisher(self.binding)
        payload = self.env.from_string(config['actions'][0]['data']['payload'])
        for state in ('on', 'off', 'unknown', 'unavailable', 'broken'):
            self.state = state
            data = json.loads(payload.render())
            self.assertEqual(set(data), {'schema', 'state', 'observed_at'})
            self.assertEqual(data['state'], 'unknown' if state == 'broken' else state)

    def test_confirmation_and_periodic_reconnect_triggers_remain_required(self):
        for binding in (None, {}, {'entity_id': 'light.example'},
                        {'entity_id': 'light.example', 'confirmed': False}):
            with self.assertRaises(ValueError):
                build_persistent_lamp_publisher(binding)
        config = build_persistent_lamp_publisher(self.binding)
        self.assertEqual((config['mode'], config['max']), ('queued', 2))
        self.assertIn({'trigger': 'time_pattern', 'seconds': '/30'}, config['triggers'])
        self.assertIn({'trigger': 'mqtt', 'topic': 'homeassistant/status', 'payload': 'online'}, config['triggers'])


if __name__ == '__main__':
    unittest.main()
