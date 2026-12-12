# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Synthetic contract tests, not actual room or runtime qualification."""
import copy
import importlib.util
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location('heldout_bridge_check',
    Path(__file__).with_name('check-room-monitor-heldout-bridge.py'))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class HeldoutBridgeTests(unittest.TestCase):
    def pair(self):
        values = [dict(channel=channel, value='unknown') for channel in check.bridge.VALUES]
        for value in values:
            if value['channel'] == 'monitors.soldering':
                value['value'] = 'music'
        values = check.row_values(values, 0, '#000000')
        active = [{**value, 'value': 'printing'} if value['channel'] == 'monitors.soldering'
                  else value for value in values]
        music = dict(schema=1, kind='ambient-room-monitor-light-response-capture',
                     synthetic_fixture=True, complete=True, seconds=.05, scene_sha256='a'*64,
                     graphics={'renderer': 'synthetic'}, values=values,
                     rows=[dict(zip(('id', 'mask', 'color', 'basis'), row))
                           for row in check.monitor.sample_contract()])
        printing = dict(seconds=.05, exposure=1.05, scene_sha256='a'*64,
                        graphics=music['graphics'], case='pets', active=active,
                        rows=[{**row, 'values': check.row_values(active, row['mask'], row['color'])}
                              for row in music['rows']])
        return printing, music

    def test_exact_twelve_heldouts_selected(self):
        before, after = self.pair()
        pairs = check.validate_pair(before, after, 1)
        self.assertEqual(len(pairs), 12)
        self.assertEqual([index for index, _ in pairs], list(range(28, 40)))

    def test_pose_source_backend_and_original_exposure_required(self):
        before, after = self.pair()
        for key, value in (('seconds', 0), ('scene_sha256', 'b'*64),
                           ('graphics', {'renderer': 'different'}), ('complete', False),
                           ('synthetic_fixture', False), ('schema', True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check.validate_pair(before, {**after, key: value}, 1)
        for phase in (True, -1, 320, .05):
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                check.validate_pair(before, after, phase)
        with self.assertRaises(ValueError):
            check.validate_pair({**before, 'exposure': 2}, after, 1)

    def test_other_room_changes_missing_channels_and_wrong_baseline_rejected(self):
        before, after = self.pair()
        for channel in ('lights.tall', 'cheerlights.color', 'panda.presence', 'monitors.soldering'):
            changed = copy.deepcopy(after)
            next(value for value in changed['values'] if value['channel'] == channel)['value'] = 'changed'
            with self.subTest(channel=channel), self.assertRaises(ValueError):
                check.validate_pair(before, changed, 1)
        changed = copy.deepcopy(after)
        changed['values'][0] = changed['values'][1]
        with self.assertRaises(ValueError):
            check.validate_pair(before, changed, 1)

    def test_case_order_and_case_context_must_match(self):
        before, after = self.pair()
        changed = copy.deepcopy(after)
        changed['rows'][28], changed['rows'][29] = changed['rows'][29], changed['rows'][28]
        with self.assertRaises(ValueError):
            check.validate_pair(before, changed, 1)
        changed = copy.deepcopy(before)
        changed['rows'][28]['values'][0]['value'] = 'on'
        with self.assertRaises(ValueError):
            check.validate_pair(changed, after, 1)
        changed = copy.deepcopy(before)
        next(value for value in changed['active'] if value['channel'] == 'panda.presence')['value'] = 'absent'
        with self.assertRaises(ValueError):
            check.validate_pair(changed, after, 1)

    def test_reference_decode_rejects_nonopaque_negative_and_nonfinite(self):
        # Broadcasted synthetic raw frames exercise the actual full-frame decoder.
        rgba = np.ones((1080, 1920, 4), dtype='<f2')
        self.assertEqual(check.linear_rgba(rgba.tobytes()).shape, (1080, 1920, 4))
        for channel, value in ((3, 0), (0, -1), (0, np.nan), (0, np.inf)):
            rgba[0, 0] = 1
            rgba[0, 0, channel] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                check.linear_rgba(rgba.tobytes())


if __name__ == '__main__':
    unittest.main()
