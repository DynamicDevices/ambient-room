# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Whole-room subscriber, prepared renderer and single-writer lifecycle.

No CLI, credentials, asset admission or service activation lives here. The
caller owns qualified renderers, prepared playlists and the original writer.
Unsupported contexts keep the renderer's existing refusal/holding behaviour.
One session may run once; recovery must be explicit, not an implicit retry.
"""
import math
import time

from room_audio_clock_frames import AudioClockFrameSource
from room_frame_source import RoomFrameSource
from room_seasonal_audio import SeasonalAudioSource


class RoomStreamSession:
    def __init__(self, observer, render, reconnecting, unavailable, *,
                 everyday=None, christmas=None, render_with_playback=None,
                 now=lambda: time.time() * 1000, wall_time=time.time):
        if not all(callable(getattr(observer, name, None))
                   for name in ('start', 'close', 'snapshot')):
            raise ValueError('read-only room observer lifecycle required')
        if not callable(wall_time):
            raise ValueError('deadline clock required')
        if (everyday is None) != (christmas is None):
            raise ValueError('both prepared seasonal sources required')
        if render_with_playback is not None and everyday is None:
            raise ValueError('monitor playback requires produced seasonal audio')
        frames = RoomFrameSource(observer.snapshot, render, reconnecting, unavailable,
                                 width=1920, height=1080, now=now,
                                 render_with_playback=render_with_playback)
        self.audio = (None if everyday is None else
                      SeasonalAudioSource(everyday, christmas, observer.snapshot, now=now))
        self.frames = (AudioClockFrameSource(frames, self.audio)
                       if render_with_playback is not None else frames)
        self.observer, self.wall_time = observer, wall_time
        self._used = False

    def run(self, writer, media, target, deadline, *, network=False, seconds=None,
            on_state=None):
        if self._used:
            raise ValueError('stream session already used; no implicit restart')
        if (not callable(getattr(writer, 'encode_twin', None))
                or type(network) is not bool
                or type(deadline) not in (int, float) or not math.isfinite(deadline)
                or deadline <= self.wall_time()
                or seconds is not None and (type(seconds) not in (int, float)
                    or not math.isfinite(seconds) or seconds <= 0)
                or on_state is not None and not callable(on_state)):
            raise ValueError('writer and unexpired explicit stream bounds required')
        self._used = True
        try:
            # start() may partially establish a connection before raising;
            # cleanup must run even in that case, with no second writer.
            self.observer.start()
            if deadline <= self.wall_time():
                raise ValueError('stream deadline elapsed during observer startup')
            return writer.encode_twin(media, None, target, deadline, None,
                frame_source=self.frames, audio_source=self.audio,
                width=1920, height=1080, network=network, seconds=seconds,
                paced=True, on_state=on_state)
        finally:
            self.observer.close()
