# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_state import decode, RoomState, TOPICS


class LegacyLampTests(unittest.TestCase):
    def test_existing_permanent_publisher_utc_offset_is_normalized_not_rejected(self):
        now=datetime.datetime(2026,12,11,2,30,tzinfo=datetime.timezone.utc)
        store=RoomState(now=lambda:now.timestamp()*1000)
        store.connection(True)
        for stamp in ('2026-12-11T02:30:00+00:00','2026-12-11T02:30:00.000000+00:00',
                      '2026-12-11T02:30:00Z','2026-12-11T02:30:00.000Z'):
            with self.subTest(stamp=stamp):
                payload=json.dumps({'schema':1,'state':'on','observed_at':stamp}).encode()
                self.assertTrue(store.accept(TOPICS['lights.tall'],payload))
                row=store.snapshot()['records'][0]
                self.assertEqual(row['observed_at'],'2026-12-11T02:30:00.000Z')
                self.assertEqual(row['expires_at'],now.timestamp()*1000+90000)
                self.assertEqual(row['source'],'ha')

    def test_no_non_utc_offsets_or_legacy_on_other_topics(self):
        now=datetime.datetime(2026,12,11,2,30,tzinfo=datetime.timezone.utc).timestamp()*1000
        for stamp in ('2026-12-11T02:30:00','2026-12-11T03:30:00+01:00','2026-12-11T02:30:00+00:01'):
            payload=json.dumps({'schema':1,'state':'on','observed_at':stamp}).encode()
            self.assertIsNone(decode(TOPICS['lights.tall'],payload,now))
        payload=json.dumps({'schema':1,'state':'on','observed_at':'2026-12-11T02:30:00+00:00'}).encode()
        self.assertIsNone(decode(TOPICS['lights.small'],payload,now))
