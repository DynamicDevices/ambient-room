# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Whole-room observation to frame boundary, not a qualified asset catalogue.

The caller supplies a prepared renderer with the same snapshot/time interface.
It must reject unsupported geometry instead of substituting a fixture. No
network, second encoder, worker, retry, authority or device control lives here.
"""
import copy
import json
import math
import time

import numpy as np

from room_compositor import render_plan
from room_state import MAX_SNAPSHOT_BYTES


class RoomFrameSource:
    def __init__(self, snapshot, render, reconnecting, unavailable, *,
                 width=1920, height=1080, now=lambda: time.time() * 1000,
                 render_with_playback=None):
        if not all(callable(value) for value in (snapshot, render, now)):
            raise ValueError('snapshot, prepared renderer and clock required')
        if render_with_playback is not None and not callable(render_with_playback):
            raise ValueError('explicit prepared playback renderer required')
        if (type(width) is not int or type(height) is not int
                or not 1 <= width <= 2560 or not 1 <= height <= 1440):
            raise ValueError('bounded frame dimensions required')
        self.width, self.height = width, height
        for frame in (reconnecting, unavailable):
            self._check(frame)
        # These copies are owned by this adapter, not later renderer writes.
        self.reconnecting, self.unavailable = reconnecting.copy(), unavailable.copy()
        self.reconnecting.flags.writeable = self.unavailable.flags.writeable = False
        self.snapshot, self.render, self.now = snapshot, render, now
        self.render_with_playback = render_with_playback
        # Build once: no artwork/font loading on the paced frame writer.
        # Small fixed bitmap alphabet avoids a font/image package on the guest.
        glyphs = {
            'U': (17,17,17,17,17,17,14), 'P': (30,17,17,30,16,16,16),
            'D': (30,17,17,17,17,17,30), 'A': (14,17,17,31,17,17,17),
            'T': (31,4,4,4,4,4,4), 'I': (14,4,4,4,4,4,14),
            'N': (17,25,25,21,19,19,17), 'G': (14,17,16,23,17,17,14),
            'L': (16,16,16,16,16,16,31), 'H': (17,17,17,31,17,17,17),
            'S': (15,16,16,14,1,1,30), '.': (0,0,0,0,0,6,6),
            'R': (30,17,17,30,20,18,17), 'O': (14,17,17,17,17,17,14),
            'M': (17,27,21,21,17,17,17),
            ' ': (0,0,0,0,0,0,0),
        }
        self._updating_badges = {}
        for state, label in (('room-updating', 'UPDATING LIGHTS...'),
                             ('room-context-updating', 'UPDATING ROOM...')):
            badge = np.empty((18, 132, 3), dtype=np.uint8)
            badge[:] = (22, 32, 38)
            for column, letter in enumerate(label):
                for row, bits in enumerate(glyphs[letter]):
                    for bit in range(5):
                        if bits & (1 << (4-bit)):
                            badge[5+row, 5+column*6+bit] = (235, 186, 98)
            badge = np.repeat(np.repeat(badge, 2, axis=0), 2, axis=1)
            badge.flags.writeable = False
            self._updating_badges[state] = badge

    def _check(self, frame):
        if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8
                or frame.shape != (self.height, self.width, 3)):
            raise ValueError('matching RGB frame required')

    def frame(self, elapsed):
        return self._frame(elapsed)

    def frame_with_playback(self, elapsed, playback):
        # Opt-in only. Do not silently drop a supplied clock by calling the old
        # renderer. The same room snapshot, holding and final expiry gates apply.
        if self.render_with_playback is None:
            raise ValueError('prepared whole-room playback renderer not configured')
        if (type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0
                or not math.isfinite(elapsed * 20)):
            raise ValueError('finite video phase required')
        index = round(elapsed * 20)
        if (elapsed != index / 20 or type(playback) is not dict
                or type(playback.get('samplePosition')) is not int
                or playback['samplePosition'] != index * 2400 or playback.get('sampleRate') != 48000):
            raise ValueError('exact produced-audio snapshot required')
        return self._frame(elapsed, playback)

    def _frame(self, elapsed, playback=None):
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError('finite video time required')
        try:
            before = self.now()
            snapshot = self.snapshot()
            if len(json.dumps(snapshot, allow_nan=False).encode()) > MAX_SNAPSHOT_BYTES:
                raise ValueError('snapshot exceeds contract')
            plan = render_plan(snapshot, before)
            deadlines = tuple(row['expires_at'] for row in plan['observations'].values()
                              if 'expires_at' in row)
            if not deadlines:
                return self.unavailable, 'unavailable'
            # Partial unknown/unavailable channels are valid room data, not a
            # reason to pretend every channel is disconnected or turn it off.
            selected = {'schema': 1, 'records': [copy.deepcopy(row)
                        for row in plan['observations'].values() if 'expires_at' in row]}
        except Exception:
            return self.unavailable, 'unavailable'
        try:
            image = (self.render(selected, before, elapsed) if playback is None else
                     self.render_with_playback(selected, before, elapsed, copy.deepcopy(playback)))
            self._check(image)
            state = getattr(self.render, 'presentation_state', 'room')
            if state not in ('room', 'room-updating', 'room-context-updating'):
                raise ValueError('valid room presentation status required')
            if state in self._updating_badges:
                image = image.copy()
                h, w = min(36, self.height), min(264, self.width)
                image[:h, :w] = self._updating_badges[state][:h, :w]
                image.flags.writeable = False
        except Exception:
            # Never log renderer exceptions, which might contain private data.
            return self.reconnecting, 'holding'
        try:
            after = self.now()
            if (type(after) not in (int, float) or not math.isfinite(after)
                    or after < before or any(deadline <= after for deadline in deadlines)):
                return self.unavailable, 'unavailable'
        except Exception:
            return self.unavailable, 'unavailable'
        return image, state
