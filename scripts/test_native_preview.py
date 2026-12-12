# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT/'guest'))
spec = importlib.util.spec_from_file_location('native_preview', ROOT/'guest/stream-native-preview.py')
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


class ScenarioTests(unittest.TestCase):
    def values(self):
        from room_state import VALUES
        # Invalid values are deliberately rejected at sampling, never admitted
        # by a schema/count check alone.
        return [dict(schema=1, channel=key, source='ha', value='on') for key in VALUES]

    def test_refuses_real_observation_freshness(self):
        values = self.values()
        values[0]['observed_at'] = '2026-12-12T00:00:00Z'
        with self.assertRaises(ValueError):
            preview.PreviewScenario(values)

    def test_does_not_accept_snapshot_as_scenario(self):
        with self.assertRaises(ValueError):
            preview.PreviewScenario({'schema': 1, 'records': self.values()})

    def test_lifecycle_and_invalid_values(self):
        scenario = preview.PreviewScenario(self.values())
        self.assertEqual(scenario.snapshot()['records'], [])
        scenario.start()
        with self.assertRaises(ValueError):
            scenario.snapshot()
        with self.assertRaises(ValueError):
            scenario.start()

    def test_synthetic_clock_over_multiple_wire_lifetimes(self):
        from room_state import VALUES, source, MAX_AGE
        values = [dict(schema=1, channel=key, source=source(key), value=options[0])
                  for key, options in VALUES.items()]
        clock = [1800000000000]
        scenario = preview.PreviewScenario(values, now=lambda: clock[0])
        scenario.start()
        before = scenario.snapshot()
        clock[0] += 3*MAX_AGE
        after = scenario.snapshot()
        self.assertEqual(len(after['records']), 18)
        for old, new in zip(before['records'], after['records']):
            self.assertEqual(old['value'], new['value'])
            self.assertNotEqual(old['observed_at'], new['observed_at'])
            self.assertLess(old['expires_at'], clock[0])
            self.assertEqual(new['expires_at'], clock[0]+MAX_AGE)
        self.assertFalse(any('observed_at' in row for row in values))
        scenario.close()
        self.assertEqual(scenario.snapshot()['records'], [])
        with self.assertRaises(ValueError):
            scenario.start()


if __name__ == '__main__':
    unittest.main()
