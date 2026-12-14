# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Read-only, one-image cache for original prepared browser player artwork.

Fixture only. The caller owns bounded manifest parsing and production admission.
Missing metadata/image keys return None, never previously cached artwork.
"""
import hashlib
import json
import math
import os
import re
import stat
import numpy as np
from PIL import Image


def _plain(value):
    return type(value) is str and bool(value.strip()) and not any(ord(c) < 32 or ord(c) == 127 for c in value)


def player_artwork_key(value):
    if (type(value) is not dict or value.get('status') != 'playing' or value.get('playing') is not True
            or value.get('levels', 'missing') is not None or type(value.get('tracks')) is not list
            or not value['tracks'] or type(value.get('index')) is not int
            or not 0 <= value['index'] < len(value['tracks'])):
        raise ValueError('playing metadata without fabricated or discarded EQ required')
    tracks, seen = [], set()
    for row in value['tracks']:
        if (type(row) is not dict or type(row.get('id')) is not str or not row['id'] or row['id'] in seen
                or not _plain(row.get('title')) or type(row.get('durationSeconds')) not in (int, float)
                or not math.isfinite(row['durationSeconds']) or not 1 <= row['durationSeconds'] <= 120):
            raise ValueError('bounded native track metadata required')
        frames = round(row['durationSeconds'] * 48000)
        if abs(frames - row['durationSeconds'] * 48000) > 1e-6:
            raise ValueError('exact native sample duration required')
        seen.add(row['id'])
        tracks.append([row['id'], row['title'], frames])
    elapsed, transition = value.get('elapsedSeconds'), value.get('transitionTitle')
    if (type(elapsed) not in (int, float) or not math.isfinite(elapsed)
            or not 0 <= elapsed <= value['tracks'][value['index']]['durationSeconds']
            or transition is not None and not _plain(transition)):
        raise ValueError('bounded actual playback position and plain transition required')
    return json.dumps([1, tracks, value['index'], math.floor(elapsed), 'playing', transition, None],
                      separators=(',', ':'), ensure_ascii=False)


class PreparedPlayerArtwork:
    @staticmethod
    def recolour(texture,colour):
        """Change only the admitted neutral indicator, without file IO."""
        if (not isinstance(texture,np.ndarray) or texture.dtype!=np.uint8
                or texture.shape!=(360,640,3) or texture.flags.writeable
                or colour is not None and (type(colour) is not str
                    or re.fullmatch('#[0-9a-fA-F]{6}',colour) is None)):
            raise ValueError('owned prepared artwork and validated colour required')
        pixels=texture.copy()
        pixels[22:28,600:610]=([90,98,107] if colour is None else
            [int(colour[offset:offset+2],16) for offset in (1,3,5)])
        return np.frombuffer(pixels.tobytes(),np.uint8).reshape(360,640,3)

    def __init__(self, root, manifest, *, player_source_sha256, allow_fixture=False):
        if (allow_fixture is not True or type(manifest) is not dict
                or type(player_source_sha256) is not str or not re.fullmatch('[0-9a-f]{64}', player_source_sha256)
                or type(manifest.get('schema')) is not int or manifest.get('schema') != 1 or manifest.get('kind') != 'ambient-room-prepared-player-artwork'
                or manifest.get('prepared_only') is not True or manifest.get('colour_policy') != 'neutral-only'
                or (manifest.get('width'), manifest.get('height')) != (640, 360)
                or manifest.get('player_source_sha256') != player_source_sha256
                or type(manifest.get('records')) is not list or not manifest['records']):
            raise ValueError('explicit source-bound prepared artwork fixture required')
        self._records, self._cached_key, self._cached, self._fd = {}, None, None, None
        for row in manifest['records']:
            if (type(row) is not dict or type(row.get('key')) is not str or row['key'] in self._records
                    or row.get('file') != hashlib.sha256(row['key'].encode()).hexdigest() + '.png'
                    or type(row.get('sha256')) is not str or not re.fullmatch('[0-9a-f]{64}', row['sha256'])
                    or type(row.get('bytes')) is not int or row['bytes'] <= 0):
                raise ValueError('unique exact-key hashed PNG records required')
            self._records[row['key']] = (row['file'], row['sha256'], row['bytes'])
        try:
            self._fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            with self._open('room-player-display.js') as handle:
                if hashlib.file_digest(handle, 'sha256').hexdigest() != player_source_sha256:
                    raise ValueError('original artwork source digest mismatch')
        except BaseException:
            self.close()
            raise

    def _open(self, name):
        handle = os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._fd), 'rb')
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            handle.close()
            raise ValueError('regular owned artwork file required')
        return handle

    def texture(self, playback, *, cheerlights_color=None):
        if self._fd is None:
            raise ValueError('artwork source closed')
        if cheerlights_color is not None and (type(cheerlights_color) is not str or not re.fullmatch('#[0-9a-fA-F]{6}', cheerlights_color)):
            raise ValueError('validated CheerLights colour required')
        key = player_artwork_key(playback)
        if key not in self._records:
            self._cached_key, self._cached = None, None
            return None
        if key != self._cached_key:
            # Release the former image before loading another one.
            self._cached_key, self._cached = None, None
            name, digest, size = self._records[key]
            with self._open(name) as handle:
                if os.fstat(handle.fileno()).st_size != size or hashlib.file_digest(handle, 'sha256').hexdigest() != digest:
                    raise ValueError('prepared artwork PNG changed')
                handle.seek(0)
                with Image.open(handle) as image:
                    if image.format != 'PNG' or image.size != (640, 360):
                        raise ValueError('exact browser canvas PNG required')
                    pixels = np.asarray(image.convert('RGBA'))
                    if not np.all(pixels[:, :, 3] == 255):
                        raise ValueError('opaque original player artwork required')
                    rgb = pixels[:, :, :3].copy()
            if not np.all(rgb[22:28, 600:610] == [90, 98, 107]):
                raise ValueError('neutral indicator slot required')
            self._cached = rgb.tobytes()
            self._cached_key = key
        pixels = np.frombuffer(self._cached, np.uint8).reshape(360, 640, 3)
        if cheerlights_color is not None:
            pixels = self.recolour(pixels,cheerlights_color)
        return pixels

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
        self._fd, self._cached_key, self._cached = None, None, None
