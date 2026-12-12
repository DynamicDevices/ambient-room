# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
from datetime import datetime, timedelta, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / 'scripts/guest/stream-restart-guard.py'
spec = importlib.util.spec_from_file_location('restart_guard', SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class RestartTests(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime(2030, 1, 1, tzinfo=timezone.utc)
        self.stamp = self.deadline.isoformat()

    def test_before_deadline(self):
        self.assertTrue(guard.restart_allowed(self.stamp, now=self.deadline - timedelta(microseconds=1)))

    def test_at_and_after_deadline(self):
        for now in (self.deadline, self.deadline + timedelta(seconds=1)):
            self.assertFalse(guard.restart_allowed(self.stamp, now=now))

    def test_invalid_missing_naive_deadlines_fail_closed(self):
        for stamp in (None, '', 'not-a-date', '2030-01-01', '2030-01-01T00:00:00', 'x' * 65, 123):
            self.assertFalse(guard.restart_allowed(stamp, now=self.deadline))

    def test_offset_and_z_have_same_boundary(self):
        now = self.deadline - timedelta(seconds=1)
        for stamp in ('2030-01-01T00:00:00Z', '2030-01-01T01:00:00+01:00'):
            self.assertTrue(guard.restart_allowed(stamp, now=now))
            self.assertFalse(guard.restart_allowed(stamp, now=self.deadline))

    def test_execcondition_exit_status_and_no_output(self):
        for stamp, status in (('2000-01-01T00:00:00Z', 1), ('invalid', 1), (None, 1),
                              ((datetime.now(timezone.utc) + timedelta(days=1)).isoformat(), 0)):
            env = dict(os.environ)
            if stamp is None:
                env.pop('STOP_AT', None)
            else:
                env['STOP_AT'] = stamp
            result = subprocess.run([sys.executable, str(SCRIPT)], env=env,
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, status)
            self.assertEqual(result.stdout, b'')
            self.assertEqual(result.stderr, b'')

    def test_dropin_is_opt_in_and_does_not_replace_other_controls(self):
        text = (ROOT / 'scripts/guest/40-bounded-restart.conf').read_text()
        for line in ('StartLimitIntervalSec=5min', 'StartLimitBurst=3',
                     'Restart=on-failure', 'RestartSec=5s',
                     'ExecCondition=/usr/bin/python3 /opt/ambient-room/stream-restart-guard.py'):
            self.assertIn(line, text.splitlines())
        self.assertNotIn('Environment=', text)
        self.assertNotIn('ExecStart=', text)
        self.assertNotIn('Restart=always', text)
        self.assertIn('Restart=no', (ROOT / 'scripts/guest/ambient-room.service').read_text())


if __name__ == '__main__':
    unittest.main()
