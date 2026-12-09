# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar
import datetime
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("lamp_state", Path(__file__).parents[1] / "scripts/guest/lamp_state.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class StateTests(unittest.TestCase):
    def setUp(self):
        self.clock = 1800000000.0
        self.mono = 100.0
        self.lamp = module.LampState(now=lambda: self.clock, monotonic=lambda: self.mono)

    def message(self, state="on", timestamp=None):
        at = self.clock if timestamp is None else timestamp
        return json.dumps({"schema": 1, "state": state, "observed_at": datetime.datetime.fromtimestamp(at, datetime.timezone.utc).isoformat()}).encode()

    def test_connection_and_reconnect_need_fresh_snapshot(self):
        self.assertEqual(self.lamp.snapshot(), "unknown")
        self.assertFalse(self.lamp.accept(self.message()))
        self.lamp.connection(True)
        self.assertTrue(self.lamp.accept(self.message()))
        self.assertEqual(self.lamp.snapshot(), "on")
        self.lamp.connection(False)
        self.assertEqual(self.lamp.snapshot(), "unknown")
        self.lamp.connection(True)
        self.assertEqual(self.lamp.snapshot(), "unknown")

    def test_off_and_unavailable_are_different(self):
        self.lamp.connection(True)
        for state in ("on", "off", "unavailable", "unknown"):
            self.clock += 1
            self.assertTrue(self.lamp.accept(self.message(state)))
            self.assertEqual(self.lamp.snapshot(), state)

    def test_stale_replay_future_duplicate_and_out_of_order(self):
        self.lamp.connection(True)
        for at in (self.clock - 91, self.clock + 6):
            self.assertFalse(self.lamp.accept(self.message(timestamp=at)))
        self.assertTrue(self.lamp.accept(self.message()))
        self.assertFalse(self.lamp.accept(self.message()))
        self.assertFalse(self.lamp.accept(self.message("off", self.clock - 1)))
        self.clock += 91
        self.assertEqual(self.lamp.snapshot(), "unknown")

    def test_monotonic_age_survives_wall_clock_changes(self):
        self.lamp.connection(True)
        self.assertTrue(self.lamp.accept(self.message()))
        self.clock -= 3600
        self.mono += 91
        self.assertEqual(self.lamp.snapshot(), "unknown")

    def test_malformed_and_oversized_messages_are_rejected(self):
        self.lamp.connection(True)
        for data in (b'{"schema":1,"schema":1}', b'null', b'[]', b'{}', b'X'*1025,
                     b'{"schema":true,"state":"on","observed_at":"2026-01-01"}',
                     self.message("execute something"), self.message()[:-1]):
            self.assertFalse(self.lamp.accept(data))


if __name__ == "__main__":
    unittest.main()
