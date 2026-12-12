# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from holding_frame import HoldingFrameSource


class HoldingTests(unittest.TestCase):
    def setUp(self):
        self.state = 'on'
        self.broken = False
        self.calls = []

        def render(state):
            self.calls.append(state)
            if self.broken:
                raise RuntimeError('private exception must not escape')
            return 'room-' + state

        self.source = HoldingFrameSource(lambda _: self.state, render, 'holding-card', 'unknown-card')

    def test_normal_frames(self):
        self.assertEqual(self.source.frame(0), ('room-on', 'on'))
        self.state = 'off'
        self.assertEqual(self.source.frame(1), ('room-off', 'off'))

    def test_disconnected_and_recovery(self):
        for state in ('unknown', 'unavailable'):
            self.state = state
            self.assertEqual(self.source.frame(0), ('unknown-card', state))
        self.assertEqual(self.calls, [])
        self.state = 'on'
        self.assertEqual(self.source.frame(1), ('room-on', 'on'))

    def test_snapshot_exception_does_not_invent_observed_state(self):
        def bad(_):
            raise RuntimeError('private broker details')
        self.source.snapshot = bad
        self.assertEqual(self.source.frame(0), ('unknown-card', 'unavailable'))

    def test_malformed_state(self):
        for state in (None, {}, [], True, 'invalid'):
            self.state = state
            self.assertEqual(self.source.frame(0), ('unknown-card', 'unknown'))

    def test_render_failure_recovers_without_restarting_writer(self):
        self.broken = True
        self.assertEqual(self.source.frame(0), ('holding-card', 'holding'))
        self.broken = False
        self.assertEqual(self.source.frame(1), ('room-on', 'on'))

    def test_missing_frame_uses_holding_card(self):
        self.source.render = lambda _: None
        self.assertEqual(self.source.frame(0), ('holding-card', 'holding'))

    def test_shutdown_is_not_swallowed(self):
        def stop(_):
            raise KeyboardInterrupt()
        self.source.snapshot = stop
        with self.assertRaises(KeyboardInterrupt):
            self.source.frame(0)


if __name__ == '__main__':
    unittest.main()
