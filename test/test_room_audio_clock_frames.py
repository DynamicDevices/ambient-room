# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_audio_clock_frames import AudioClockFrameSource
from room_seasonal_audio import SeasonalAudioSource, RATE


class AudioClockFrameTests(unittest.TestCase):
    def setUp(self):
        self.audio = SeasonalAudioSource(np.zeros(RATE, np.int16), np.ones(RATE, np.int16),
                                         lambda: {'schema': 1, 'records': []})
        self.received = []
        self.result = (object(), 'room')
        def frame(seconds, playback):
            self.received.append((seconds, playback))
            return self.result
        self.provider = SimpleNamespace(frame_with_playback=frame)
        self.frames = AudioClockFrameSource(self.provider, self.audio)

    def test_exact_samples_across_loops_without_advancing_audio(self):
        for index in range(63):
            sample = index * 2400
            while self.audio.position <= sample:
                self.audio.render()
            position = self.audio.position
            self.assertIs(self.frames.frame(index / 20), self.result)
            self.assertEqual(self.audio.position, position)
            playback = self.received[-1][1]
            self.assertEqual(playback['samplePosition'], sample)
            self.assertEqual(playback['elapsedSeconds'], (sample % RATE) / RATE)
            self.assertIsNone(playback['levels'])

    def test_refuses_unrendered_history_and_nonwriter_phases(self):
        with self.assertRaises(ValueError):
            self.frames.frame(0)
        self.audio.render()
        for seconds in (.001, -1, True, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                self.frames.frame(seconds)
        self.audio.render()
        with self.assertRaises(ValueError):
            self.frames.frame(0)
        with self.assertRaises(ValueError):
            AudioClockFrameSource(SimpleNamespace(), self.audio)

    def test_rejects_false_metadata_or_provider_clock_mutation(self):
        self.audio.render()
        self.audio.playback = lambda sample: {'samplePosition': sample + 1, 'sampleRate': RATE}
        with self.assertRaises(ValueError):
            self.frames.frame(0)
        self.assertEqual(self.received, [])
        self.audio.playback = lambda sample: {'samplePosition': sample, 'sampleRate': RATE}
        self.provider.frame_with_playback = lambda seconds, playback: self.audio.render()
        with self.assertRaises(ValueError):
            self.frames.frame(0)
