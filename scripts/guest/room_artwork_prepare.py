# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""One event-driven artwork reader; frame selection never touches the disk.

Caller owns the admitted artwork provider and must stop this worker before
closing it. Metadata comes from produced PCM, not a second audio clock.
"""
import copy
from dataclasses import dataclass
import math
import re
import threading

import numpy as np
from room_player_artwork import player_artwork_key


@dataclass(frozen=True)
class PreparedArtwork:
    version: int
    key: tuple
    texture: np.ndarray


class ArtworkPreparer:
    def __init__(self, artwork):
        if not callable(getattr(artwork, 'texture', None)):
            raise ValueError('admitted prepared artwork provider required')
        self.artwork=artwork
        self._condition=threading.Condition()
        self._thread=self._desired=self._ready=None
        self._version=self._attempted=0
        self._closed=False
        self.failure=None

    def start(self):
        with self._condition:
            if self._closed or self._thread is not None:raise RuntimeError('artwork worker cannot restart')
            self._thread=threading.Thread(target=self._run,name='ambient-artwork-prepare',daemon=True)
            try:self._thread.start()
            except Exception:
                # A failed OS thread launch has no joinable thread. Preserve a
                # started thread's ownership if an unusual failure reports one.
                if self._thread.ident is None:self._thread=None
                raise
        return self

    def request(self, playback, *, cheerlights_color=None):
        with self._condition:
            if self._closed or self._thread is None:raise RuntimeError('artwork worker is not active')
            try:
                copied=copy.deepcopy(playback)
                if cheerlights_color is not None and (type(cheerlights_color) is not str
                        or re.fullmatch('#[0-9a-fA-F]{6}',cheerlights_color) is None):
                    raise ValueError('validated CheerLights colour required')
                colour=None if cheerlights_color is None else cheerlights_color.lower()
                key=(player_artwork_key(copied),colour)
            except Exception:
                self._desired=self._ready=None
                self._version+=1
                self._condition.notify_all()
                raise
            if self._desired is None or self._desired[1]!=key:
                self._version+=1
                self.failure=None
            self._desired=(self._version,key,copied,colour)
            self._condition.notify_all()
            return self._version

    def _selection(self):
        if (self._closed or self._desired is None or self._ready is None
                or self._ready.version!=self._desired[0]):return None
        return self._ready

    def selection(self):
        with self._condition:return self._selection()

    def wait_current(self, timeout):
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:
            raise ValueError('finite startup wait required')
        with self._condition:
            self._condition.wait_for(lambda:self._closed or self.failure is not None or self._selection() is not None,timeout)
            return self._selection()

    def close(self, *, timeout=2.):
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:
            raise ValueError('finite shutdown wait required')
        with self._condition:
            self._closed=True
            self._desired=self._ready=None
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)
            if self._thread.is_alive():raise RuntimeError('artwork worker still owns provider; do not close provider')

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda:self._closed or self._desired is not None
                                         and self._desired[0]!=self._attempted)
                if self._closed:return
                version,key,playback,colour=self._desired
                self._attempted=version
            try:
                texture=self.artwork.texture(playback,cheerlights_color=colour)
                if (not isinstance(texture,np.ndarray) or texture.dtype!=np.uint8
                        or texture.shape!=(360,640,3) or texture.flags.writeable):
                    raise ValueError('owned immutable prepared artwork required')
                texture=np.frombuffer(texture.tobytes(),np.uint8).reshape(360,640,3)
                ready=PreparedArtwork(version,key,texture)
            except Exception:
                ready=None
            with self._condition:
                if not self._closed and self._desired is not None and self._desired[0]==version:
                    if ready is None:self.failure='artwork-preparation-failed'
                    else:self._ready=ready;self.failure=None
                self._condition.notify_all()
