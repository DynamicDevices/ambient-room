#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Read-only prepared PCM playlist for the existing continuous AAC writer.

Candidate only; no live entrypoint selects this class. Each track retains the
existing 1–120 second bound. The complete playlist is never loaded into RAM.
No networking, credentials, timers, physical commands or codec resets.
"""
import hashlib
import os
import stat
import wave

import numpy as np

RATE = 48000
FRAME_SAMPLES = 1024


class PlaylistAudioSource:
    sample_rate = RATE
    frame_samples = FRAME_SAMPLES

    def __init__(self, path, manifest):
        if (type(manifest) is not dict
                or any(type(manifest.get(key)) is not int for key in ('schema', 'sampleRate', 'channels'))
                or manifest.get('schema') != 1
                or manifest.get('sampleRate') != RATE or manifest.get('channels') not in (1, 2)
                or type(manifest.get('frames')) is not int
                or manifest['frames'] < RATE
                or type(manifest.get('tracks')) is not list or not manifest['tracks']):
            raise ValueError('prepared PCM playlist manifest required')
        self.channels = manifest['channels']
        self.tracks = []
        total, identities = 0, set()
        for track in manifest['tracks']:
            if (type(track) is not dict or type(track.get('id')) is not str
                    or not track['id'] or track['id'] in identities
                    or type(track.get('title')) is not str or not track['title'].strip()
                    or type(track.get('frames')) is not int
                    or not RATE <= track['frames'] <= 120 * RATE
                    or type(track.get('startFrame')) is not int or track['startFrame'] != total):
                raise ValueError('contiguous bounded track metadata required')
            identities.add(track['id'])
            self.tracks.append({key: track[key] for key in ('id', 'title', 'frames', 'startFrame')})
            total += track['frames']
        if total != manifest['frames']:
            raise ValueError('playlist frame total mismatch')
        expected = manifest.get('wavSha256')
        if type(expected) is not str or len(expected) != 64 or any(c not in '0123456789abcdef' for c in expected):
            raise ValueError('exact WAV digest required')
        self.position, self.frames, self._file, self._wave = 0, total, None, None
        try:
            self._file = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb')
            details = os.fstat(self._file.fileno())
            if not stat.S_ISREG(details.st_mode) or details.st_size != 44 + total * 2 * self.channels:
                raise ValueError('regular prepared WAV with exact size required')
            digest = hashlib.sha256()
            while block := self._file.read(65536):
                digest.update(block)
            if digest.hexdigest() != expected:
                raise ValueError('prepared WAV digest mismatch')
            self._file.seek(0)
            self._wave = wave.open(self._file, 'rb')
            if (self._wave.getcomptype() != 'NONE' or self._wave.getnchannels() != self.channels
                    or self._wave.getsampwidth() != 2 or self._wave.getframerate() != RATE
                    or self._wave.getnframes() != total):
                raise ValueError('exact mono/stereo PCM16 48kHz source required')
        except BaseException:
            self.close()
            raise

    @property
    def closed(self):
        return self._wave is None

    def playback(self, position=None):
        """Use an explicit encoded sample position for frame-linked artwork."""
        position = self.position if position is None else position
        if type(position) is not int or position < 0:
            raise ValueError('nonnegative exact sample position required')
        offset = position % self.frames
        for index, track in enumerate(self.tracks):
            if offset < track['startFrame'] + track['frames']:
                return {'index': index, 'id': track['id'], 'title': track['title'],
                        'trackFrame': offset - track['startFrame'], 'playlistFrame': offset,
                        'position': position, 'sampleRate': RATE}
        raise RuntimeError('invalid prepared playlist timeline')

    def render(self):
        if self._wave is None:
            raise RuntimeError('playlist source closed')
        count = min(FRAME_SAMPLES, self.frames - self.position % self.frames)
        raw = self._wave.readframes(count)
        if len(raw) != count * 2 * self.channels:
            raise ValueError('prepared PCM truncated during playback')
        if count < FRAME_SAMPLES:
            self._wave.rewind()
            tail = self._wave.readframes(FRAME_SAMPLES - count)
            if len(tail) != (FRAME_SAMPLES - count) * 2 * self.channels:
                raise ValueError('prepared PCM wrap truncated')
            raw += tail
        elif (self.position + count) % self.frames == 0:
            self._wave.rewind()
        self.position += FRAME_SAMPLES
        return np.frombuffer(raw, dtype='<i2').reshape(1, FRAME_SAMPLES * self.channels)

    def close(self):
        if self._wave is not None:
            self._wave.close()
            self._wave = None
        if self._file is not None:
            self._file.close()
            self._file = None
