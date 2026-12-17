# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
import io
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/guest'))
from browser_room_transport import VideoReceiver, fresh_observation, read_packet, write_packet, sha, MAX_ENCODED_BYTES, video_batch
from room_state import TOPICS, source

AT = 1700000000000
RAW = json.dumps({'schema': 1, 'records': [dict(schema=1, channel=channel, value='unknown',
    source=source(channel), observed_at=datetime.datetime.fromtimestamp(AT/1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),
    expires_at=AT+90000) for channel in TOPICS]}, separators=(',', ':')).encode()
SOURCE = 'a' * 64
PAYLOAD = b'\x00\x00\x00\x01\x65'


def header(index=0):
    return dict(schema=1, kind='video', sequence=index, pts_us=index*50000, duration_us=50000,
                keyframe=index==0, source_sha256=SOURCE, observation_sha256=sha(RAW), payload_sha256=sha(PAYLOAD))


class TransportTests(unittest.TestCase):
    def test_target_retains_per_channel_watermarks_across_optional_absence(self):
        newer=json.loads(RAW)
        for row in newer['records']:
            row['observed_at']=datetime.datetime.fromtimestamp((AT+1)/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
            row['expires_at']=AT+90001
        current=json.dumps(newer,separators=(',',':')).encode()
        for variant in ['older','conflict','colour-after-absence']:
            receiver=VideoReceiver(SOURCE,10)
            def admit(raw,index):
                key=receiver.remember(raw,AT+10)
                return receiver.admit(dict(header(index),observation_sha256=key),PAYLOAD,
                                      now_ms=AT+10,mono=10+index*.05+.001,connected=True)
            admit(current,0);admit(current,1)
            bad=RAW;index=2
            changed=json.loads(current)
            if variant=='conflict':
                changed['records'][0]['value']='on';bad=json.dumps(changed).encode()
            if variant=='colour-after-absence':
                absent=dict(changed,records=[r for r in changed['records'] if r['channel']!='cheerlights.color'])
                admit(json.dumps(absent).encode(),2);index=3
                old=next(r for r in json.loads(RAW)['records'] if r['channel']=='cheerlights.color')
                changed['records']=[old if r['channel']=='cheerlights.color' else r for r in changed['records']]
                bad=json.dumps(changed).encode()
            with self.assertRaisesRegex(ValueError,'regressing'):admit(bad,index)
            with self.assertRaises(ValueError):receiver.finish(index)

    def test_only_absent_decorative_colour_is_optional(self):
        original=json.loads(RAW)
        def without(channel):
            return json.dumps(dict(original,records=[row for row in original['records'] if row['channel']!=channel]),separators=(',',':')).encode()
        partial=without('cheerlights.color')
        self.assertEqual(len(fresh_observation(partial,AT+100)['records']),17)
        self.assertNotIn(b'cheerlights.color',partial)
        for channel in TOPICS:
            if channel!='cheerlights.color':
                with self.assertRaises(ValueError):fresh_observation(without(channel),AT+100)
        for change in [dict(expires_at=AT+1),dict(source='ha'),dict(value='not-a-colour')]:
            bad=dict(original,records=[dict(row,**change) if row['channel']=='cheerlights.color' else row for row in original['records']])
            with self.assertRaises(ValueError):fresh_observation(json.dumps(bad).encode(),AT+100)
        duplicate=dict(original,records=original['records']+[original['records'][-1]])
        with self.assertRaises(ValueError):fresh_observation(json.dumps(duplicate).encode(),AT+100)
        receiver=VideoReceiver(SOURCE,10);key=receiver.remember(partial,AT+1)
        meta=dict(header(),observation_sha256=key)
        self.assertEqual(receiver.admit(meta,PAYLOAD,now_ms=AT+10,mono=10.1,connected=True)['sequence'],0)
        disconnected=VideoReceiver(SOURCE,10);disconnected.remember(partial,AT+1)
        with self.assertRaises(ValueError):disconnected.admit(meta,PAYLOAD,now_ms=AT+10,mono=10.1,connected=False)

    def receiver(self):
        value = VideoReceiver(SOURCE, 10)
        value.remember(RAW, AT+1)
        return value

    def test_fragmented_binary_and_truncation(self):
        class ShortWriter(io.BytesIO):
            def write(self, data):return super().write(data[:1])
        output = ShortWriter();write_packet(output, header(), PAYLOAD)
        class Fragmented(io.BytesIO):
            def read(self, n=-1):return super().read(min(n, 1))
        self.assertEqual(read_packet(Fragmented(output.getvalue())), (header(), PAYLOAD))
        with self.assertRaises(EOFError):read_packet(io.BytesIO(output.getvalue()[:-1]))
        with self.assertRaises(ValueError):read_packet(io.BytesIO(struct.pack('!II', 16385, 0)))
        with self.assertRaises(ValueError):read_packet(io.BytesIO(struct.pack('!II', 1, MAX_ENCODED_BYTES+1)))

    def test_malformed_and_duplicate_headers(self):
        for raw in [b'[]', b'{', b'\xff', b'{"schema":1,"schema":2}']:
            with self.assertRaises((ValueError, UnicodeError)):
                read_packet(io.BytesIO(struct.pack('!II', len(raw), 0)+raw))

    def test_four_frame_batch_preserves_individual_admission(self):
        value={'schema':1,'kind':'video_batch','frames':[{'header':header(i),'bytes':len(PAYLOAD)} for i in range(4)]}
        frames=video_batch(value,PAYLOAD*4);receiver=self.receiver()
        for i,(meta,payload) in enumerate(frames):
            self.assertEqual(receiver.admit(meta,payload,now_ms=AT+200,mono=10.2,connected=True)['sequence'],i)
        self.assertEqual(receiver.finish(4),{'frames':4,'bytes':20})
        for bad in [dict(value,frames=[]),dict(value,frames=value['frames']*2),
                    dict(value,frames=[{'header':header(),'bytes':True}]),
                    dict(value,extra=True)]:
            with self.assertRaises(ValueError):video_batch(bad,PAYLOAD*4)
        with self.assertRaises(ValueError):video_batch(value,PAYLOAD*4+b'x')
        with self.assertRaises(ValueError):video_batch(value,PAYLOAD*3)
        corrupt=video_batch(value,PAYLOAD*3+b'wrong');receiver=self.receiver()
        for meta,payload in corrupt[:3]:receiver.admit(meta,payload,now_ms=AT+200,mono=10.2,connected=True)
        with self.assertRaises(ValueError):receiver.admit(*corrupt[3],now_ms=AT+200,mono=10.2,connected=True)

    def test_exact_fresh_source_and_pts(self):
        receiver = self.receiver()
        self.assertEqual(receiver.admit(header(), PAYLOAD, now_ms=AT+10, mono=10.1, connected=True)['sequence'], 0)
        receiver.admit(header(1), PAYLOAD, now_ms=AT+60, mono=10.15, connected=True)
        self.assertEqual(receiver.finish(2), {'frames':2, 'bytes':10})
        with self.assertRaises(ValueError):receiver.admit(header(2), PAYLOAD, now_ms=AT+100, mono=10.2, connected=True)

    def test_source_expiry_disconnect_replay_and_lag_fail_closed(self):
        for changes, now, mono, connected in [({'source_sha256':'b'*64},AT+1,10.1,True),
                ({'observation_sha256':'c'*64},AT+1,10.1,True), ({'sequence':1},AT+1,10.1,True),
                ({'pts_us':1},AT+1,10.1,True), ({},AT+90000,10.1,True), ({},AT+1,12.001,True),
                ({},AT+1,10.1,False), ({'payload_sha256':'d'*64},AT+1,10.1,True)]:
            receiver = self.receiver();value=header();value.update(changes)
            with self.assertRaises(ValueError):receiver.admit(value,PAYLOAD,now_ms=now,mono=mono,connected=connected)
            with self.assertRaises(ValueError):receiver.admit(header(),PAYLOAD,now_ms=AT+1,mono=10.1,connected=True)
            with self.assertRaises(ValueError):receiver.finish(1)

    def test_unknown_is_truthful_but_incomplete_or_expired_snapshot_is_not(self):
        self.assertEqual(len(fresh_observation(RAW,AT+1)['records']),18)
        with self.assertRaises(ValueError):fresh_observation(RAW,AT+90000)
        with self.assertRaises(ValueError):fresh_observation(b'{"schema":1,"records":[]}',AT+1)


if __name__ == '__main__':unittest.main()
