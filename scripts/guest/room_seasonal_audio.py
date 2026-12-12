#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""Original PCM loops, fresh helper selection and one continuous audio clock.

No device calls, networking or AAC encoder here. This optional candidate is not
selected by any live entrypoint. Bounded PCM loops or verified file-backed
playlists advance through mode changes; only their gains change, avoiding a
restarted musical phrase on every HA heartbeat. Callers retain ownership of
playlist handles and must close them after the writer stops, including failures.
"""
import math
import time
import wave

import numpy as np
from room_state import record, VALUES
from room_playlist_audio import PlaylistAudioSource

RATE = 48000
FRAME_SAMPLES = 1024
FADE_SAMPLES = RATE


def load_loop(path):
    """Accept only bounded local mono PCM16, not arbitrary media/URLs."""
    with wave.open(str(path), 'rb') as source:
        frames = source.getnframes()
        if (source.getcomptype() != 'NONE' or source.getnchannels() != 1
                or source.getsampwidth() != 2 or source.getframerate() != RATE
                or not RATE <= frames <= 120 * RATE):
            raise ValueError('bounded 48kHz mono PCM16 loop required')
        raw = source.readframes(frames + 1)
    if len(raw) != frames * 2:
        raise ValueError('incomplete PCM loop')
    return np.frombuffer(raw, dtype='<i2')


def christmas_enabled(snapshot, now):
    """Missing/stale/invalid helper falls back; this is not an observed off."""
    if (type(now) not in (int, float) or not math.isfinite(now)
            or type(snapshot) is not dict or set(snapshot) != {'schema', 'records'}
            or type(snapshot['schema']) is not int or snapshot['schema'] != 1
            or type(snapshot['records']) is not list
            or len(snapshot['records']) > len(VALUES)):
        return False
    helpers = [row for row in snapshot['records']
               if type(row) is dict and row.get('channel') == 'christmas.mode']
    if len(helpers) != 1:
        return False
    helper = record(helpers[0], now)
    return bool(helper and helper['expires_at'] > now and helper['value'] == 'on')


class SeasonalAudioSource:
    sample_rate = RATE
    frame_samples = FRAME_SAMPLES

    def __init__(self, everyday, christmas, snapshot, *, now=lambda: time.time() * 1000):
        if not callable(snapshot) or not callable(now):
            raise ValueError('observation and clock callbacks required')
        loops = []
        for pcm in (everyday, christmas):
            if isinstance(pcm, PlaylistAudioSource):
                # The caller owns/ closes these read-only file-backed sources.
                # Never load an entire multi-track sequence to satisfy a loop API.
                if pcm.position != 0 or pcm.closed or any(pcm is other for other in loops):
                    raise ValueError('distinct fresh prepared playlist required')
                loops.append(pcm)
                continue
            if (not isinstance(pcm, np.ndarray) or pcm.dtype != np.int16
                    or pcm.ndim != 1 or not RATE <= len(pcm) <= 120 * RATE):
                raise ValueError('bounded mono PCM16 loop required')
            owned = pcm.copy()
            owned.flags.writeable = False
            loops.append(owned)
        self._everyday, self._christmas = loops
        self.channels = max(getattr(source, 'channels', 1) for source in loops)
        self.snapshot, self.now = snapshot, now
        self.position = 0
        self.selection = 'everyday'
        self._from, self._to, self._at = 0., 0., 0

    def _weight(self, position):
        return self._from + (self._to - self._from) * np.clip(
            (position - self._at) / FADE_SAMPLES, 0., 1.)

    def _samples(self, source, indices):
        if isinstance(source, PlaylistAudioSource):
            if source.position != self.position:
                raise ValueError('prepared playlist clock diverged')
            samples = source.render().reshape(FRAME_SAMPLES, source.channels)
        else:
            samples = source[indices % len(source)].reshape(FRAME_SAMPLES, 1)
        return np.broadcast_to(samples, (FRAME_SAMPLES, self.channels))

    def playback(self, position):
        """Display metadata for an explicit sample in the last rendered block.

        This describes produced PCM, not network delivery or listener output.
        The video writer must pass its exact sample position; no wall clock or
        unbounded transition history is inferred here. No EQ without measurement.
        """
        if (type(position) is not int or not self.position - FRAME_SAMPLES <= position < self.position
                or position < 0):
            raise ValueError('sample in latest rendered audio block required')
        winter = float(self._weight(position))
        sources = []
        for kind, source, gain in (('everyday', self._everyday, 1 - winter),
                                   ('christmas', self._christmas, winter)):
            if isinstance(source, PlaylistAudioSource):
                if source.closed or source.position != self.position:
                    raise ValueError('prepared playlist clock unavailable')
                timeline = source.playback(position)
                tracks = [{'id': row['id'], 'title': row['title'],
                           'durationSeconds': row['frames'] / RATE} for row in source.tracks]
                index, elapsed = timeline['index'], timeline['trackFrame'] / RATE
            else:
                tracks = [{'id': kind, 'title': kind.capitalize() + ' PCM loop',
                           'durationSeconds': len(source) / RATE}]
                index, elapsed = 0, (position % len(source)) / RATE
            sources.append({'kind': kind, 'gain': gain, 'tracks': tracks,
                            'index': index, 'elapsedSeconds': elapsed})
        chosen = sources[int(winter >= .5)]
        other = sources[int(winter < .5)]
        transition = other['tracks'][other['index']]['title'] if 0 < winter < 1 else None
        return {'tracks': chosen['tracks'], 'index': chosen['index'],
                'elapsedSeconds': chosen['elapsedSeconds'], 'playing': True,
                'status': 'playing', 'levels': None, 'transitionTitle': transition,
                'samplePosition': position, 'sampleRate': RATE, 'mix': sources}

    def render(self):
        # Inspect once per frame, never once per sample. Errors cannot stop the
        # accepted everyday music or manufacture a fresh Christmas observation.
        try:
            seasonal = christmas_enabled(self.snapshot(), self.now())
        except Exception:
            seasonal = False
        selection = 'christmas' if seasonal else 'everyday'
        if selection != self.selection:
            self._from = float(self._weight(self.position))
            self._to, self._at = float(seasonal), self.position
            self.selection = selection
        indices = self.position + np.arange(FRAME_SAMPLES, dtype=np.int64)
        winter = self._weight(indices)[:, None]
        # Convex gains preserve PCM headroom even during rapid reversals.
        # Both sources always advance, including the currently inaudible one.
        # Same-state HA acknowledgements cannot restart the playlist timeline.
        everyday = self._samples(self._everyday, indices)
        christmas = self._samples(self._christmas, indices)
        pcm = np.rint(everyday * (1 - winter) + christmas * winter).astype(np.int16)
        self.position += FRAME_SAMPLES
        return pcm.reshape(1, FRAME_SAMPLES * self.channels)
