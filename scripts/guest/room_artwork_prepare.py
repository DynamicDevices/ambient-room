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
from room_player_artwork import PreparedPlayerArtwork, player_artwork_key


@dataclass(frozen=True)
class PreparedArtwork:
    version: int
    key: tuple
    texture: np.ndarray


class ArtworkPreparer:
    def __init__(self, artwork, *, prefetch=False):
        if not callable(getattr(artwork, 'texture', None)) or type(prefetch) is not bool:
            raise ValueError('admitted prepared artwork provider required')
        self.artwork=artwork
        self._prefetch=prefetch
        self._condition=threading.Condition()
        self._thread=self._desired=self._ready=None
        self._future_images=()
        self._prefetch_attempted=0
        self._prefetch_finished=0
        self._lookahead_version=0
        self._mix_signature=None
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
                self._future_images=()
                self._version+=1
                self._lookahead_version+=1
                self._mix_signature=None
                self._condition.notify_all()
                raise
            cached=next((image for image in (*self._future_images,self._ready)
                         if image is not None and image.key[0]==key[0]),None)
            if (self.failure is None and cached is not None and cached.key!=key
                    and type(self.artwork) is PreparedPlayerArtwork):
                # The admitted provider changes ONLY this small colour slot.
                # The title/timer key must match exactly; never reuse old text.
                cached=PreparedArtwork(self._version,key,self.artwork.recolour(cached.texture,colour))
            elif cached is not None and cached.key!=key:
                cached=None
            changed=self._desired is None or self._desired[1]!=key
            signature=self._mix_key(copied) if self._prefetch else None
            if changed or signature!=self._mix_signature:
                self._lookahead_version+=1
                self._mix_signature=signature
            if changed:
                self._version+=1
                self.failure=None
            self._desired=(self._version,key,copied,colour)
            if cached is not None and cached.key==key:
                # Only the actual produced-audio request can select this key.
                if self._ready is None or self._ready.version!=self._version or self._ready.key!=key:
                    self._ready=PreparedArtwork(self._version,key,cached.texture)
                    self._attempted=self._version
                    # Keep the other bounded variants for an imminent fade
                    # boundary; only this actual request selects an image.
            elif cached is None:
                self._future_images=()
            self._condition.notify_all()
            return self._version

    def _selection(self):
        if (self._closed or self._desired is None or self._ready is None
                or self._ready.version!=self._desired[0]):return None
        return self._ready

    def selection(self):
        with self._condition:return self._selection()

    @property
    def _prefetched(self):
        # Preserve the existing single-preview inspection/wait interface.
        return next(iter(self._future_images),None)

    def wait_current(self, timeout):
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:
            raise ValueError('finite startup wait required')
        with self._condition:
            self._condition.wait_for(lambda:self._closed or self.failure is not None or self._selection() is not None,timeout)
            return self._selection()

    def wait_prefetched(self, timeout):
        """Finite startup/test wait only; future artwork is never a selection."""
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:
            raise ValueError('finite startup wait required')
        with self._condition:
            if not self._prefetch:return None
            self._condition.wait_for(lambda:self._closed or self._desired is None
                or self.failure is not None or self._prefetch_finished==self._lookahead_version,timeout)
            return self._prefetched

    def close(self, *, timeout=2.):
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:
            raise ValueError('finite shutdown wait required')
        with self._condition:
            self._closed=True
            self._desired=self._ready=None
            self._future_images=()
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)
            if self._thread.is_alive():raise RuntimeError('artwork worker still owns provider; do not close provider')

    @staticmethod
    def _next_lookup(playback):
        """One speculative image lookup, NOT produced PCM or display metadata."""
        candidate=copy.deepcopy(playback)
        index=candidate['index']
        elapsed=math.floor(candidate['elapsedSeconds'])+1
        if elapsed>=candidate['tracks'][index]['durationSeconds']:
            candidate['index']=(index+1)%len(candidate['tracks'])
            elapsed=0
        candidate['elapsedSeconds']=elapsed
        # Never fabricate an audio position for speculative image preparation.
        candidate.pop('samplePosition',None)
        candidate.pop('sampleRate',None)
        return candidate if player_artwork_key(candidate)!=player_artwork_key(playback) else None

    @classmethod
    def _mix_key(cls, playback):
        """Image lookahead identity, independent of gain and the PCM clock."""
        mix=playback.get('mix')
        if type(mix) is not list or len(mix)!=2:return None
        try:
            return tuple(player_artwork_key({**playback,**source,'transitionTitle':None}) for source in mix)
        except (KeyError,IndexError,TypeError,ValueError):return None

    @classmethod
    def _lookups(cls, playback):
        """Image-only lookahead for the two-source seasonal mix.

        Each source contributes this/next second with no caption or the other
        source's current/next title. At most four bases by three captions,
        excluding the current key: at most eleven future images.
        Never invent PCM positions or select a future display state.
        """
        current=player_artwork_key(playback)
        next_second=cls._next_lookup(playback)
        mix=playback.get('mix')
        if type(mix) is not list or len(mix)!=2:
            return [] if next_second is None else [next_second]
        sources=[]
        try:
            for source in mix:
                # Validate each actual source's track metadata using the same
                # key contract; speculative keys never enter playback().
                value={**playback,**source}
                player_artwork_key(value)
                sources.append([base for base in (value,cls._next_lookup(value)) if base is not None])
            if not any(player_artwork_key(base)==current for bases in sources for base in bases):
                return [] if next_second is None else [next_second]
        except (KeyError,IndexError,TypeError,ValueError):
            return [] if next_second is None else [next_second]
        found={current}
        result=[]
        for index,bases in enumerate(sources):
            captions=[None]+[base['tracks'][base['index']]['title'] for base in sources[1-index]]
            for base in bases:
                for caption in captions:
                    candidate=copy.deepcopy(base)
                    candidate['transitionTitle']=caption
                    candidate.pop('samplePosition',None)
                    candidate.pop('sampleRate',None)
                    key=player_artwork_key(candidate)
                    if key not in found:
                        found.add(key)
                        result.append(candidate)
        return result

    def _read(self,playback,colour,version):
        texture=self.artwork.texture(playback,cheerlights_color=colour)
        if (not isinstance(texture,np.ndarray) or texture.dtype!=np.uint8
                or texture.shape!=(360,640,3) or texture.flags.writeable):
            raise ValueError('owned immutable prepared artwork required')
        texture=np.frombuffer(texture.tobytes(),np.uint8).reshape(360,640,3)
        return PreparedArtwork(version,(player_artwork_key(playback),colour),texture)

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda:self._closed or self._desired is not None
                    and (self._desired[0]!=self._attempted or self._prefetch
                         and self._selection() is not None and self._prefetch_attempted!=self._lookahead_version))
                if self._closed:return
                version,key,playback,colour=self._desired
                lookahead_version=self._lookahead_version
                future=version==self._attempted
                if future:self._prefetch_attempted=lookahead_version
                else:self._attempted=version
                cached={image.key:image for image in (*self._future_images,self._ready) if image is not None}
            try:
                if future:
                    images=[]
                    for lookup in self._lookups(playback):
                        with self._condition:
                            if (self._closed or self._desired is None or self._desired[0]!=version
                                    or self._lookahead_version!=lookahead_version):break
                        lookup_key=(player_artwork_key(lookup),colour)
                        image=cached.get(lookup_key)
                        try:
                            if image is None:image=self._read(lookup,colour,version)
                            images.append(PreparedArtwork(version,lookup_key,image.texture))
                        except Exception:pass  # A speculative miss is not current failure.
                    ready=tuple(images)
                else:
                    ready=self._read(playback,colour,version)
            except Exception:
                ready=None
            with self._condition:
                desired=self._desired
                if future:self._prefetch_finished=lookahead_version
                if not self._closed and desired is not None:
                    if future and desired[0]==version and self._lookahead_version==lookahead_version:
                        # A missing future image cannot invalidate today's
                        # current image. An actual miss still fails normally.
                        self._future_images=ready or ()
                        matching=next((image for image in self._future_images if image.key==desired[1]),None)
                        if matching is not None and self._selection() is None:
                            self._ready=PreparedArtwork(desired[0],matching.key,matching.texture)
                            self._attempted=desired[0]
                            self.failure=None
                    elif not future and desired[0]==version:
                        if ready is None:self.failure='artwork-preparation-failed'
                        else:self._ready=ready;self.failure=None
                self._condition.notify_all()
