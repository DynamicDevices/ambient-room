# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Diagnostic tall-lamp status handoff around an exact-context motion renderer.

Caller owns the single writer and both already-started preparers. The normal
MotionFrameRenderer guard is unchanged. This stage never admits production,
starts workers, loads contexts, captures, publishes or controls physical devices.
"""
import math

import numpy as np

from room_animation_assets import _digest
from room_compositor import render_plan
from room_light_response import LIGHT_CHANNELS
from room_motion_renderer import MotionFrameRenderer
from room_native_compositor import DisplayTransform


class TallLampStatusMotionRenderer:
    def __init__(self, full, region, region_preparer, compositor, projector, *,
                 expected_backend, allow_fixture=False, backend='rust', native_executable=None):
        if allow_fixture is not True or not isinstance(full, MotionFrameRenderer):
            raise ValueError('explicit diagnostic admission and owned full renderer required')
        reference=region._reference
        scene=full.motion._reference.scene_sha256
        if (not _digest(expected_backend) or reference.scene_sha256!=scene
                or reference.geometry_sha256!=full.geometry
                or reference.exposure!=full.motion._reference.exposure
                or (region.width,region.height)!=(210,90)
                or region.complete_cycle is not True or tuple(region._phases)!=tuple(range(320))
                or region._external_preparation is not True
                or compositor.scene_sha256!=scene or compositor.geometry_sha256!=full.geometry
                or projector.scene_sha256!=scene or projector.backend_sha256!=expected_backend
                or not callable(getattr(region,'render_selection',None))
                or not callable(getattr(region_preparer,'request',None))
                or not callable(getattr(region_preparer,'selection',None))):
            raise ValueError('complete matching scene/context/backend/region required')
        self.full,self.region,self.preparer=full,region,region_preparer
        self.compositor,self.projector=compositor,projector
        self.scene,self.geometry,self.backend=scene,full.geometry,expected_backend
        self.exposure=reference.exposure
        self._display=DisplayTransform(self.exposure,backend=backend,native_executable=native_executable)

    def _selection(self, preparer, mask, color, version=None):
        selected=preparer.selection()
        tick=self.full.clock()
        if (selected.current is not True or selected.failure is not None
                or selected.frame is None or selected.requested is None
                or selected.frame.request.version!=selected.requested.version
                or version is not None and selected.requested.version!=version
                or selected.requested.mask!=mask or selected.requested.color!=color.lower()
                or type(tick) not in (int,float) or not math.isfinite(tick)
                or selected.requested.valid_until<=tick):
            raise ValueError('current matching fresh status lighting required')
        return selected

    def __call__(self, snapshot, observed_now, elapsed):
        if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<0:
            raise ValueError('finite nonnegative video time required')
        plan=render_plan(snapshot,observed_now)
        tall=plan['observations']['lights.tall']
        if tall['value'] in ('on','off'):
            # Do not keep a cached status label when the source becomes known.
            return self.full(snapshot,observed_now,elapsed)
        if tall['value'] not in ('unknown','unavailable') or 'expires_at' not in tall:
            raise ValueError('fresh explicit status observation required; missing/stale uses holding')
        powers=[plan['observations'][channel]['value'] for channel in LIGHT_CHANNELS]
        if any(value not in ('on','off') for value in powers[1:]):
            raise ValueError('other unknown lamps still need their own qualified artwork')
        deadlines=[row['expires_at'] for row in plan['observations'].values() if 'expires_at' in row]
        tick=self.full.clock()
        if type(tick) not in (int,float) or not math.isfinite(tick) or min(deadlines)<=observed_now:
            raise ValueError('fresh caller-derived status lighting lifetime required')
        until=tick+(min(deadlines)-observed_now)/1000
        mask=sum((value=='on')<<index for index,value in enumerate(powers))
        color=plan['observations']['cheerlights.color']['value']
        version=self.preparer.request(mask,color,valid_until=until)
        # Only the internal illumination basis sees off. The original observation
        # stays untouched and its status is painted before anything is returned.
        normalized=dict(snapshot,records=[dict(row,value='off') if row['channel']=='lights.tall'
                                          else dict(row) for row in snapshot['records']])
        image=self.full(normalized,observed_now,elapsed)
        if (not isinstance(image,np.ndarray) or image.shape!=(1080,1920,3)
                or image.dtype!=np.uint8 or image.flags.writeable or not image.flags.c_contiguous):
            raise ValueError('immutable exact full-frame output required')
        full_selection=self._selection(self.full.preparer,mask,color)
        selection=self._selection(self.preparer,mask,color,version)
        index=math.floor((elapsed%16)*20+1e-8)%320
        linear=self.region.render_selection(selection,index,clock=self.full.clock)
        cube=self.compositor.compose(linear,tall['value'],scene_sha256=self.scene,
                                     geometry_sha256=self.geometry,mask=mask)
        projected=self.projector.project(cube,scene_sha256=self.scene,backend_sha256=self.backend)
        pixels=self._display.display(projected)
        if pixels.shape!=(33,106,3) or pixels.dtype!=np.uint8:
            raise ValueError('exact projected status display region required')
        # Assemble immutable output once. Copying a full mutable candidate and
        # then converting it to bytes needlessly allocated another1080p frame.
        # Views keep every unchanged byte; no arithmetic or threshold changes.
        base=memoryview(image).cast('B')
        patch=memoryview(pixels.tobytes())
        stride=1920*3;left=970*3;right=1076*3;patch_stride=106*3
        parts=[base[:488*stride]]
        for row in range(33):
            start=(488+row)*stride
            parts.extend((base[start:start+left],patch[row*patch_stride:(row+1)*patch_stride],
                          base[start+right:start+stride]))
        parts.append(base[521*stride:])
        result=np.frombuffer(b''.join(parts),dtype=np.uint8).reshape(image.shape)
        latest=self._selection(self.preparer,mask,color,version)
        full_latest=self._selection(self.full.preparer,mask,color,full_selection.requested.version)
        if latest.frame is not selection.frame or full_latest.frame is not full_selection.frame:
            raise ValueError('lighting changed during status composition')
        return result

    def close(self):self._display.close()

    def __enter__(self):return self

    def __exit__(self,*_):self.close()
