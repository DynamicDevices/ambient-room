# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
from ha_cheerlights_publisher import build_publisher, RAW_TOPIC, STATE_TOPIC


class ColourPublisherTests(unittest.TestCase):
    def test_exact_input_output_and_no_scheduled_freshness(self):
        config = build_publisher('2026-12-12T00:47:12Z')
        self.assertEqual(config['triggers'], [{'trigger': 'mqtt', 'topic': RAW_TOPIC, 'qos': 0}])
        self.assertEqual(config['mode'], 'restart')
        publish = config['actions'][-1]
        self.assertEqual(publish['action'], 'mqtt.publish')
        self.assertEqual(publish['data']['topic'], STATE_TOPIC)
        self.assertTrue(publish['data']['retain'])
        self.assertIn('90000', publish['data']['payload'])
        self.assertIn('trigger.payload|trim|lower', publish['data']['payload'])
        self.assertEqual(config['actions'][:2], config['conditions'])
        self.assertIn('<= 64', config['conditions'][1]['value_template'])
        self.assertIn('^#[a-fA-F0-9]{6}$', config['conditions'][1]['value_template'])

    def test_cutoff_cannot_be_missing_or_template_injection(self):
        for value in (None, '', '{{now()}}', '2026-12-12T00:47:12+00:00', '2026-12-12T00:47:12.123Z'):
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                build_publisher(value)
