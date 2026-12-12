# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Opt-in 20Hz frame-source adapter for the existing single-writer loop.

No clocks, timers, audio advancement or pixel synthesis. The existing writer
renders PCM before the corresponding video frame; the provider receives that
exact produced sample's playlist metadata, not a helper's desired selection.
No live entrypoint selects this adapter yet.
"""
import math


class AudioClockFrameSource:
    def __init__(self, frame_source, audio_source):
        if (not callable(getattr(frame_source, 'frame_with_playback', None))
                or getattr(audio_source, 'sample_rate', None) != 48000
                or getattr(audio_source, 'frame_samples', None) != 1024
                or not callable(getattr(audio_source, 'playback', None))):
            raise ValueError('20Hz provider and bounded sample-clock PCM source required')
        self._frames, self._audio = frame_source, audio_source

    def frame(self, seconds):
        if (type(seconds) not in (int, float) or not math.isfinite(seconds)
                or seconds < 0 or not math.isfinite(seconds * 20)):
            raise ValueError('finite nonnegative video phase required')
        index = round(seconds * 20)
        if seconds != index / 20:
            raise ValueError('exact 20Hz writer video phase required')
        sample = index * 2400
        position = self._audio.position
        # playback() refuses future/unrendered samples and discarded history.
        playback = self._audio.playback(sample)
        if (type(playback) is not dict or type(playback.get('samplePosition')) is not int
                or playback['samplePosition'] != sample or playback.get('sampleRate') != 48000
                or self._audio.position != position):
            raise ValueError('produced PCM metadata does not match the video sample')
        result = self._frames.frame_with_playback(seconds, playback)
        if self._audio.position != position:
            raise ValueError('frame provider advanced the single writer audio clock')
        return result
