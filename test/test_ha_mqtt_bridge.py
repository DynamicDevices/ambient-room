# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
from ha_mqtt_bridge import expand_private_bridge, public_bridge
from guest.room_state import TOPICS


class BridgeTests(unittest.TestCase):
    def test_exact_outbound_additions_preserve_original_bytes_and_tall(self):
        original = ('connection owned\nremote_password fixture-only\nbridge_insecure false\n'
                    'topic dd/ambient-room/v1/lights/tall/state out 1\n')
        candidate = expand_private_bridge(original)
        self.assertTrue(candidate.startswith(original))
        rules = [row for row in candidate.splitlines() if row.startswith('topic ')]
        self.assertEqual(len(rules), 18)
        self.assertEqual(set(rules), {'topic ' + topic + ' out 1' for topic in TOPICS.values()})
        self.assertEqual(expand_private_bridge(candidate), candidate)

    def test_refuses_unrelated_or_wildcard_rules_and_duplicate_tall(self):
        tall = 'topic dd/ambient-room/v1/lights/tall/state out 1\n'
        for source in ('', tall.rstrip(), tall * 2, tall + 'topic # both 1\n',
                       tall + 'topic unrelated/state out 1\n', tall.replace('out 1', 'in 1')):
            with self.subTest(source=source), self.assertRaises(ValueError):
                expand_private_bridge(source)

    def test_public_bridge_is_one_inbound_topic_without_credentials_or_notifications(self):
        config = public_bridge('012345abcdef')
        self.assertIn('address mqtt.cheerlights.com:1883\n', config)
        self.assertIn('notifications false\n', config)
        self.assertEqual([row for row in config.splitlines() if row.startswith('topic ')],
                         ['topic cheerlightsRGB in 0 dd/ambient-room/input/'])
        for forbidden in ('password', 'username', ' out ', ' both ', '#', '+', 'tls'):
            self.assertNotIn(forbidden, config)
        self.assertNotEqual(config, public_bridge('abcdef012345'))

    def test_refuses_client_id_injection(self):
        for value in ('', 'household-name', 'abcdef012345\nnotifications true', None):
            with self.assertRaises(ValueError):
                public_bridge(value)
