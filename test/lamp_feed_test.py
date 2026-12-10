# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
import hashlib
import hmac
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/guest'))
from lamp_feed import LatestState, signed_body

class FeedTest(unittest.TestCase):
    def test_latest_only_and_reconnect(self):
        state = LatestState()
        state.connection(True)
        now = datetime.datetime.now(datetime.timezone.utc)
        def message(value, at):
            return json.dumps({'schema': 1, 'state': value, 'observed_at': at.isoformat().replace('+00:00', 'Z')}).encode()
        self.assertTrue(state.accept(message('on', now)))
        self.assertTrue(state.accept(message('off', now + datetime.timedelta(milliseconds=1))))
        self.assertEqual(state.pending.qsize(), 1)
        self.assertEqual(state.pending.get_nowait()['state'], 'off')
        self.assertFalse(state.accept(message('on', now)))
        state.connection(False)
        self.assertEqual(state.snapshot(), 'unknown')
        self.assertFalse(state.accept(message('on', now + datetime.timedelta(milliseconds=2))))
        state.connection(True)
        self.assertTrue(state.accept(message('unavailable', now)))

    def test_signature(self):
        value = {'schema': 1, 'state': 'on', 'observed_at': '2026-12-09T20:00:00Z'}
        body, headers = signed_body(value, 'a' * 64, 1000)
        self.assertEqual(body, json.dumps(value, separators=(',', ':')).encode())
        self.assertEqual(headers['X-Ambient-Time'], '1000000')
        self.assertEqual(headers['X-Ambient-Signature'], hmac.new(('a' * 64).encode(), b'1000000\n' + body, hashlib.sha256).hexdigest())

if __name__ == '__main__':
    unittest.main()
