# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Finite exact-source context selection, one owned native graph at a time.

No observation renewal, source aliases, device access or live admission. A new
state without prepared assets fails to holding rather than reusing old pixels.
"""
import copy
from dataclasses import dataclass
import math
from pathlib import Path
import threading
import time

import numpy as np

from room_animation_assets import _digest, _fields, _read, _sha
from room_compositor import render_plan
from room_light_response import response_key


@dataclass(frozen=True)
class ContextRequest:
    version: int
    member: dict
    observed_now: int | float
    valid_until: float


class ContextPreparing(ValueError):
    """A supported exact context is loading, not an asset/render failure."""


class NativeRoomContexts:
    def __init__(self, members, *, native_executable, max_asset_bytes, expected_size,
                 shutdown_timeout=2., clock=time.monotonic):
        if (not callable(clock) or type(shutdown_timeout) not in (int,float)
                or not math.isfinite(shutdown_timeout) or shutdown_timeout<0):
            raise ValueError('finite context shutdown and monotonic clock required')
        self._members=members
        self._native=native_executable;self._allowance=max_asset_bytes;self._size=expected_size
        self._active=None;self._key=None;self._pose=None;self._failed=None
        self._started=False;self._closed=False;self._closing=False;self._poisoned=False
        self._condition=threading.Condition();self._graph=threading.Lock()
        self._desired=None;self._version=0;self._attempted=0;self._thread=None
        self._clock=clock;self.shutdown_timeout=shutdown_timeout
        self.has_prepared_player=any(member['has_player'] for member in members)
        self.presentation_state='holding'
        self._previous=None

    def start(self):
        with self._condition:
            if self._started or self._closed:raise RuntimeError('context runtime cannot restart')
            self._started=True
            self._thread=threading.Thread(target=self._run,name='ambient-context-prepare',daemon=True)
            self._thread.start()
        return self

    def _check(self):
        if not self._started or self._closing or self._closed or self._poisoned:
            raise RuntimeError('context runtime is not active')

    def _request(self,snapshot,now):
        with self._condition:
            self._check()
            try:
                plan=render_plan(snapshot,now)
                candidates=[];keys={}
                for member in self._members:
                    pose=member['pose']
                    if plan['wardrobe'] in ('open','closed') and pose!=plan['wardrobe']:continue
                    if plan['wardrobe'] not in ('open','closed') and self._pose is not None and pose!=self._pose:continue
                    if pose not in keys:keys[pose]=response_key(snapshot,now,pose)
                    if keys[pose]==member['geometry']:candidates.append(member)
                if len(candidates)!=1:raise ValueError('no unique prepared native room context')
                deadlines=[row['expires_at'] for row in plan['observations'].values() if 'expires_at' in row]
                if not deadlines or min(deadlines)<=now:raise ValueError('fresh observed room state required')
            except BaseException:
                # Unsupported input cancels pending publication, not just its
                # current render. A slow old request must not become current.
                self._desired=None;self._version+=1;self._condition.notify_all()
                self._previous=None
                raise
            selected=candidates[0];key=selected['geometry']
            if self._failed==key:raise ValueError('native context failed; no unchanged automatic retry')
            if (self._desired is None or self._desired.member['geometry']!=key
                    or self._desired.valid_until<=self._clock()):self._version+=1
            self._desired=ContextRequest(self._version,selected,now,
                self._clock()+(min(deadlines)-now)/1000)
            self._condition.notify_all()
            return self._desired

    def _current(self,request):
        return (not self._closing and not self._poisoned and self._desired is not None
            and self._desired.version==request.version and self._desired.valid_until>self._clock())

    def _retire(self):
        # Called only by the graph-lock owner. On failure retain the graph and
        # poison selection; never close its pipe under a live preparer thread.
        with self._condition:
            runtime=self._active;self._key=None
        if runtime is not None:
            try:runtime.close()
            except BaseException:
                with self._condition:self._poisoned=True;self._condition.notify_all()
                raise
        with self._condition:self._active=None;self._condition.notify_all()

    def _run(self):
        from room_native_config import load_offline_runtime
        while True:
            with self._condition:
                self._condition.wait_for(lambda:self._closing or self._poisoned or
                    self._desired is not None and self._desired.version!=self._attempted
                    and self._desired.member['geometry']!=self._key)
                if self._closing or self._poisoned:return
                request=self._desired;self._attempted=request.version
            with self._graph:
                with self._condition:
                    if not self._current(request):continue
                try:
                    self._retire()
                    with self._condition:
                        if not self._current(request):continue
                    runtime,_=load_offline_runtime(request.member['path'],native_executable=self._native,
                        max_asset_bytes=self._allowance,now=request.observed_now,expected_size=self._size,
                        expected_config_sha256=request.member['sha256'])
                    with self._condition:self._active=runtime
                    runtime.start()
                    with self._condition:
                        if self._current(request):
                            self._key=request.member['geometry'];self._pose=request.member['pose']
                            self._failed=None;self._condition.notify_all()
                            continue
                    self._retire()  # Superseded/expired requests cannot publish.
                except BaseException:
                    try:
                        if not self._poisoned:self._retire()
                    except BaseException:
                        pass  # _retire retained ownership and poisoned selection.
                    with self._condition:
                        self._failed=request.member['geometry'];self._condition.notify_all()
                        if self._poisoned:return

    def _acquire(self,request,*,timeout=None):
        acquired=(self._graph.acquire(False) if timeout is None
                  else self._graph.acquire(timeout=max(0.,timeout)))
        if not acquired:raise ContextPreparing('native context is preparing')
        try:
            with self._condition:
                self._check()
                if not self._current(request) or self._key!=request.member['geometry']:
                    raise ContextPreparing('native context is preparing or superseded')
                return self._active
        except BaseException:
            self._graph.release()
            raise

    def _remember(self,image,request,state):
        # One owned frame, not another native graph. Never retain player pixels:
        # their track/level indication must follow the actual produced audio.
        width,height=self._size
        if (not isinstance(image,np.ndarray) or image.dtype!=np.uint8
                or image.shape!=(height,width,3) or state not in ('room','room-updating')):
            raise ValueError('matching complete RGB context frame required')
        if self.has_prepared_player or state!='room':return
        frame=image.copy();frame.flags.writeable=False
        with self._condition:
            if self._current(request):
                self._previous=(frame,request.member['geometry'],request.valid_until)

    def _pending_frame(self,request):
        with self._condition:
            self._check()
            if (self.has_prepared_player or not self._current(request)
                    or self._failed==request.member['geometry'] or self._previous is None):
                raise ContextPreparing('no valid previous room presentation')
            frame,key,deadline=self._previous
            if key==request.member['geometry'] or deadline<=self._clock():
                raise ContextPreparing('previous room presentation expired')
            # Clearly labelled old presentation, never claimed as the new state.
            # New requests cannot renew this frame's original observation life.
            self.presentation_state='room-context-updating'
            return frame

    def __call__(self,snapshot,now,elapsed):
        self.presentation_state='holding'
        if (type(elapsed) not in (int,float) or not math.isfinite(elapsed)
                or elapsed<0 or not math.isfinite(elapsed*20)):
            raise ValueError('finite video phase required')
        request=self._request(snapshot,now)
        try:runtime=self._acquire(request)
        except ContextPreparing:return self._pending_frame(request)
        try:
            image=runtime(snapshot,now,elapsed)
            self.presentation_state=runtime.presentation_state
            self._remember(image,request,runtime.presentation_state)
            return image
        except BaseException:
            with self._condition:self._previous=None
            raise
        finally:self._graph.release()

    def render_with_playback(self,snapshot,now,elapsed,playback):
        self.presentation_state='holding'
        runtime=self._acquire(self._request(snapshot,now))
        try:
            if runtime.player is None:
                if render_plan(snapshot,now)['observations']['monitors.soldering']['value']=='music':
                    raise ValueError('selected music monitor has no prepared player')
                image=runtime(snapshot,now,elapsed)
            else:
                image=runtime.render_with_playback(snapshot,now,elapsed,playback)
            self.presentation_state=runtime.presentation_state
            return image
        finally:self._graph.release()

    def prime(self,snapshot,now,elapsed,*,timeout):
        return self._prime(snapshot,now,elapsed,timeout=timeout)

    def prime_with_playback(self,snapshot,now,elapsed,playback,*,timeout):
        return self._prime(snapshot,now,elapsed,timeout=timeout,playback=playback)

    def _prime(self,snapshot,now,elapsed,*,timeout,playback=None):
        # Only startup/tests wait. The normal frame path never waits for loading.
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:
            raise ValueError('finite nonnegative startup wait required')
        deadline=time.monotonic()+timeout
        request=self._request(snapshot,now)
        with self._condition:
            self._condition.wait_for(lambda:not self._current(request)
                or self._failed==request.member['geometry'] or self._key==request.member['geometry'],
                timeout=max(0.,deadline-time.monotonic()))
            if self._failed==request.member['geometry']:
                raise ValueError('native context failed; no unchanged automatic retry')
        runtime=self._acquire(request,timeout=deadline-time.monotonic())
        try:
            remaining=max(0.,deadline-time.monotonic())
            image=(runtime.prime(snapshot,now,elapsed,timeout=remaining) if playback is None else
                   runtime.prime_with_playback(snapshot,now,elapsed,playback,timeout=remaining))
            self._remember(image,request,runtime.presentation_state)
            return image
        finally:self._graph.release()

    def close(self):
        with self._condition:
            if self._closed:return
            self._closing=True;self._desired=None;self._previous=None;self._condition.notify_all()
            thread=self._thread
        deadline=time.monotonic()+self.shutdown_timeout
        if thread is not None:
            thread.join(max(0.,deadline-time.monotonic()))
            if thread.is_alive():raise RuntimeError('context preparation did not stop; graph retained safely')
        if not self._graph.acquire(timeout=max(0.,deadline-time.monotonic())):
            raise RuntimeError('context render did not stop; graph retained safely')
        try:
            self._retire()
            with self._condition:self._closed=True
        finally:self._graph.release()

    def __enter__(self):return self.start()
    def __exit__(self,*_):self.close()


def load_offline_contexts(path,config,*,native_executable,max_asset_bytes,now,expected_size):
    from room_native_config import inspect_offline_runtime
    _fields(config,'schema kind synthetic_fixture scene_sha256 initial contexts')
    if (type(config['schema']) is not int or config['schema']!=1
            or config['synthetic_fixture'] is not True or not _digest(config['scene_sha256'])
            or type(config['contexts']) is not list or not config['contexts']
            or type(config['initial']) is not int or not 0<=config['initial']<len(config['contexts'])
            or native_executable is None or not Path(native_executable).is_absolute()
            or type(max_asset_bytes) is not int or max_asset_bytes<=0):
        raise ValueError('explicit bounded native offline context catalog required')
    instant=round(time.time()*1000) if now is None else now
    members=[];seen=set();initial=None
    for index,row in enumerate(config['contexts']):
        _fields(row,'file sha256')
        if type(row['file']) is not str or not row['file'] or '\0' in row['file'] or not _digest(row['sha256']):
            raise ValueError('exact local context reference required')
        target=Path(row['file']);target=target if target.is_absolute() else path.parent/target
        raw=_read(target,64*1024)
        if _sha(raw)!=row['sha256']:raise ValueError('native context configuration changed')
        _,child,snapshot,_=inspect_offline_runtime(target,raw,native_executable=native_executable,
            max_asset_bytes=max_asset_bytes,now=instant,expected_size=expected_size)
        if child['scene_sha256']!=config['scene_sha256'] or child['geometry_sha256'] in seen:
            raise ValueError('unique exact-source contexts required; no source aliases')
        seen.add(child['geometry_sha256'])
        members.append({'path':target,'sha256':row['sha256'],'geometry':child['geometry_sha256'],
                        'pose':child['wardrobe_pose'],
                        'has_player':any(key in child for key in ('player','lighting_player'))})
        if index==config['initial']:initial=copy.deepcopy(snapshot)
    return NativeRoomContexts(members,native_executable=native_executable,
        max_asset_bytes=max_asset_bytes,expected_size=expected_size),initial
