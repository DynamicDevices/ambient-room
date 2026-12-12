# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_seasonal_audio import SeasonalAudioSource,christmas_enabled,RATE,FRAME_SAMPLES


class SeasonalAudioTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime.datetime(2026,12,11,3,tzinfo=datetime.timezone.utc).timestamp()*1000
        self.mode='off'
        self.observed=self.now
        self.everyday=np.full(RATE,1000,dtype=np.int16)
        self.winter=np.full(RATE,3000,dtype=np.int16)
        self.source=SeasonalAudioSource(self.everyday,self.winter,self.snapshot,now=lambda:self.now)

    def snapshot(self):
        return {'schema':1,'records':[{'schema':1,'channel':'christmas.mode','value':self.mode,
            'source':'manual-helper','observed_at':datetime.datetime.fromtimestamp(self.observed/1000,
                datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),
            'expires_at':self.observed+90000}]}

    def advance(self,frames=48):
        for _ in range(frames):result=self.source.render()
        return result

    def test_continuous_sample_clock_and_owned_loops(self):
        self.everyday[:]=-20000
        self.assertTrue(np.all(self.source.render()==1000))
        self.assertEqual(self.source.position,FRAME_SAMPLES)
        self.assertEqual(self.source.render().shape,(1,FRAME_SAMPLES))
        self.assertEqual(self.source.position,2*FRAME_SAMPLES)

    def test_fresh_on_fades_over_one_second_without_reset_on_same_state(self):
        self.mode='on'
        first=self.source.render()
        self.assertEqual(first[0,0],1000)
        self.assertGreater(first[0,-1],first[0,0])
        self.advance()
        self.assertTrue(np.all(self.source.render()==3000))
        position=self.source.position
        self.now+=1000;self.observed=self.now
        self.assertTrue(np.all(self.source.render()==3000))
        self.assertEqual(self.source.position,position+FRAME_SAMPLES)
        self.assertEqual(self.source.selection,'christmas')

    def test_rapid_reversals_keep_continuous_gains_and_pcm_headroom(self):
        self.mode='on'
        before=self.advance(12)[0,-1]
        self.mode='off';after=self.source.render()[0,0]
        self.assertLessEqual(abs(int(after)-int(before)),1)
        self.assertTrue(np.all(self.advance() == 1000))
        for mode in ('on','off')*10:
            self.mode=mode;pcm=self.source.render()
            self.assertTrue(np.all(pcm>=1000) and np.all(pcm<=3000))

    def test_expired_unknown_unavailable_and_disconnected_fall_back_without_freshness_renewal(self):
        for missing in ('expired','unknown','unavailable','disconnected'):
            self.mode='on';self.now=self.observed
            self.source.snapshot=self.snapshot
            self.advance()
            if missing=='expired':self.now=self.observed+90000
            elif missing=='disconnected':self.source.snapshot=lambda:{'schema':1,'records':[]}
            else:self.mode=missing
            self.assertTrue(np.all(self.advance()==1000))
            self.assertEqual(self.source.selection,'everyday')
            self.assertEqual(self.snapshot()['records'][0]['observed_at'],
                datetime.datetime.fromtimestamp(self.observed/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'))

    def test_failed_observation_falls_back_without_stopping_pcm(self):
        self.mode='on';self.advance()
        def fail():raise RuntimeError('fixture observation failure')
        self.source.snapshot=fail
        self.assertTrue(np.all(self.advance()==1000))

    def test_invalid_or_duplicate_helper_and_nonfinite_clock_cannot_enable_music(self):
        self.mode='on';good=self.snapshot()
        self.assertTrue(christmas_enabled(good,self.now))
        for value in (None,{'schema':True,'records':good['records']},
                      {'schema':1,'records':good['records']*2},
                      {'schema':1,'records':good['records'],'url':'https://example.invalid'}):
            self.assertFalse(christmas_enabled(value,self.now))
        self.assertFalse(christmas_enabled(good,float('nan')))
        good['records'][0]['source']='ha'
        self.assertFalse(christmas_enabled(good,self.now))

    def test_rejects_non_mono_non_pcm_and_empty_loops(self):
        for invalid in (np.zeros(RATE,dtype=np.float32),np.zeros((1,RATE),dtype=np.int16),
                        np.zeros(0,dtype=np.int16),[0]*RATE):
            with self.assertRaises(ValueError):
                SeasonalAudioSource(invalid,self.winter,self.snapshot)
