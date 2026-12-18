# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
import json
from fractions import Fraction
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from browser_room_transport import qualification_limits, VideoReceiver, sha, MAX_ENCODED_BYTES
from browser_qualification_media import loop_plan, public_audio_metadata
from room_state import TOPICS, source
AT=1700000000000


def observation(now):
    stamp=datetime.datetime.fromtimestamp(now/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    return json.dumps({'schema':1,'records':[dict(schema=1,channel=c,value='unknown',source=source(c),observed_at=stamp,expires_at=now+90000) for c in TOPICS]}).encode()


def header(index,key,payload):
    return dict(schema=1,kind='video',sequence=index,pts_us=index*50000,duration_us=50000,keyframe=index==0,source_sha256='a'*64,observation_sha256=key,payload_sha256=sha(payload))


class TenMinuteBounds(unittest.TestCase):
    def test_exact_profiles_and_invalid_modes(self):
        self.assertEqual(qualification_limits()['frames'],320)
        self.assertEqual(qualification_limits()['video_bytes'],16777216)
        self.assertEqual(qualification_limits('ten-minute-qualification'),dict(mode='ten-minute-qualification',frames=12000,video_bytes=450000000,active_seconds=602,guest_seconds=900))
        for mode in [True,None,{},'production','ten-minute',12000]:
            with self.assertRaises(ValueError):qualification_limits(mode)

    def test_full12000frame_controlled_run_keeps_only_four_observations(self):
        receiver=VideoReceiver('a'*64,0,'ten-minute-qualification');payload=b'x'
        for index in range(12000):
            now=AT+index*50;key=receiver.remember(observation(now),now)
            receiver.admit(header(index,key,payload),payload,now_ms=now,mono=index*.05+(2 if index==11999 else .001),connected=True)
            self.assertLessEqual(len(receiver.observations),4)
        self.assertEqual(receiver.finish(12000),{'frames':12000,'bytes':12000})
        self.assertEqual(len(receiver.watermarks),18)

    def test_cumulative_active_and_message_limits_fail_closed(self):
        for variant in ['bytes','active','message']:
            receiver=VideoReceiver('a'*64,0,'ten-minute-qualification');key=receiver.remember(observation(AT),AT);payload=b'x';mono=.001
            if variant=='bytes':receiver.bytes=450000000
            if variant=='active':mono=602.001
            if variant=='message':payload=b'x'*(MAX_ENCODED_BYTES+1)
            with self.assertRaises(ValueError):receiver.admit(header(0,key,payload),payload,now_ms=AT,mono=mono,connected=True)
            self.assertTrue(receiver.failed)

    def test_source_loop_plan_keeps_content_and_accounts_for_padding(self):
        def packet(index,duration=1024):return SimpleNamespace(size=10,pts=index*1024,dts=index*1024,time_base=Fraction(1,48000),duration=duration)
        packets=[packet(i) for i in range(-1,100)];packets[-1].duration=512
        content,cycle=loop_plan(packets,48000,1024)
        self.assertEqual(content,packets[1:]);self.assertEqual(cycle,Fraction(100*1024,48000))
        for rate,size in [(44100,1024),(48000,2048)]:
            with self.assertRaises(ValueError):loop_plan(packets,rate,size)
        packets[3].pts+=1
        with self.assertRaises(ValueError):loop_plan(packets,48000,1024)

    def test_only_four_measured_audio_levels_leave_guest(self):
        metadata=dict(accepted_audio_sha256='a'*64,duration_seconds=55.34,cycle_samples=2656320,cycle_sample_rate=48000,source_packet_hashes=['private'],levels=[[i/12000,0] for i in range(12000)])
        public=public_audio_metadata(metadata,11996)
        self.assertEqual(public['levels'],metadata['levels'][-4:]);self.assertNotIn('source_packet_hashes',public)


if __name__=='__main__':unittest.main()
