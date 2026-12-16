# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Prepared parameterised monitor region; explicit offline phase admission.

prepare() belongs on a preparation worker, never the paced frame writer.
render() requires matching immutable prepared lighting and never prepares inline.
This component owns native children, not observations/audio or live admission.
"""
from contextlib import ExitStack
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_canonical_monitor import CanonicalMonitorTextureSampler, NativeDynamicCanonicalMonitor
from room_compositor import render_plan
from room_light_response import response_key, response_weights, LIGHT_CHANNELS
from room_monitor_projector import MonitorProjector
from room_native_compositor import NativeReferenceBands
from room_native_status_config import bound_asset


# Exact held-outs produced by check-room-monitor-light-response.py. Keep these
# independent of its fitting basis; runtime admission must not import a checker.
MONITOR_HELD_OUT = tuple(
    (f'held-{index}', mask, color) for index, (mask, color) in enumerate(zip(
        (0, 1, 2, 4, 8, 5, 10, 15),
        ('#ffffff', '#83c5ff', '#b34cd9', '#ffb76b', '#44dbac', '#808080', '#00ff80', '#cbaa37')))
) + tuple((f'held-unknown-{index}', mask, 'unknown')
          for index, mask in enumerate((15, 5, 10, 3)))


def validate_monitor_qualification(raw, expected_sha256, expected_scene):
    """Check pinned saved results, not a new numerical or runtime qualification."""
    if not _digest(expected_sha256) or _sha(raw) != expected_sha256:
        raise ValueError('monitor qualification report changed')
    report = _json(raw)
    if (type(report) is not dict
            or report.get('kind') != 'ambient-room-monitor-light-response-check'
            or report.get('scene_sha256') != expected_scene
            or report.get('all_references_passed') is not True
            or type(report.get('held_out')) is not list
            or len(report['held_out']) != len(MONITOR_HELD_OUT)):
        raise ValueError('passing source-bound monitor qualification required')
    for row, (case_id, mask, color) in zip(report['held_out'], MONITOR_HELD_OUT):
        if (type(row) is not dict or row.get('id') != case_id
                or type(row.get('mask')) is not int or row['mask'] != mask
                or row.get('color') != color or row.get('native_equals_python') is not True
                or type(row.get('channels_over_1')) is not int or row['channels_over_1'] != 0
                or type(row.get('cube_channels_over_1')) is not int or row['cube_channels_over_1'] != 0
                or any(type(row.get(key)) is not int or not 0 <= row[key] <= 1
                       for key in ('max_display_error', 'cube_max_display_error'))):
            raise ValueError('all twelve exact monitor held-out comparisons must pass')
    return tuple(case[0] for case in MONITOR_HELD_OUT)


@dataclass(frozen=True)
class PreparedMonitorLighting:
    owner: object
    weights: bytes
    linear: np.ndarray


class MonitorLightRegion:
    def __init__(self,manifest,arrays,*,asset_sha256,native_executable,cycle_evidence=None):
        # Internal constructor; the public loader performs source/file admission.
        self.manifest=manifest;self.arrays=arrays;self._owner=object()
        self.asset_sha256=asset_sha256;self._closed=False;self._closing=False;self._cached=None
        self._render_cached=None
        self._cycle_evidence=cycle_evidence
        self.stats={'preparations':0,'cache_hits':0,'frames':0,'render_cache_hits':0}
        self._native=None;self._projector=None;self._sum=None
        count=manifest['count'];packed=arrays['planes'].reshape(28,-1,3)
        base=packed[0,:count];coefficient=packed[0,count:count*2]
        self._binding=dict(scene_sha256=manifest['scene_sha256'],backend_sha256=manifest['backend_sha256'],
            context_sha256=manifest['geometry_sha256'])
        with ExitStack() as cleanup:
            geometry=cleanup.enter_context(CanonicalMonitorTextureSampler(
                *(arrays[name] for name in ('u','v','lod')),base,coefficient,arrays['transfer'],
                **self._binding,allow_fixture=True,backend='python'))
            # Validate projection/layout before starting any native child.
            checked=cleanup.enter_context(MonitorProjector(arrays['projection'],
                scene_sha256=manifest['scene_sha256'],backend_sha256=manifest['backend_sha256'],
                allow_fixture=True,backend='python'))
            left,top,width,height=checked.sampling_region
            if manifest['footprint']!=[left,top,width,height]:raise ValueError('monitor projection footprint changed')
            x,y=arrays['x'],arrays['y']
            if (np.any(x<0) or np.any(x>=1024) or np.any(y<0) or np.any(y>=1024)
                    or np.unique(y.astype(np.int64)*1024+x).size!=count):
                raise ValueError('unique bounded monitor response coordinates required')
            included=(x>=left)&(x<left+width)&(y>=top)&(y<top+height)
            if not included.any():raise ValueError('nonempty projected monitor response required')
            total=count*2+height*width
            if packed.shape[1]<total or np.any(packed[:,total:]!=0):
                raise ValueError('exact monitor response layout and zero padding required')
            background=packed[:,count*2:total].reshape(28,height,width,3)
            if not np.array_equal(background[:,y[included]-top,x[included]-left],packed[:,:count][:,included]):
                raise ValueError('monitor base and background response disagree')
            self._included=np.frombuffer(included.tobytes(),np.bool_)
            self._x=np.frombuffer((x[included]-left).astype('<i4').tobytes(),'<i4')
            self._y=np.frombuffer((y[included]-top).astype('<i4').tobytes(),'<i4')
            self._sum=NativeReferenceBands(native_executable,1.05);cleanup.callback(self._sum.close)
            self._native=NativeDynamicCanonicalMonitor(native_executable,geometry._transfer,
                geometry._base,geometry._coefficient,geometry._blend,geometry._gathers)
            cleanup.callback(self._native.close)
            self._projector=MonitorProjector(arrays['projection'],scene_sha256=manifest['scene_sha256'],
                backend_sha256=manifest['backend_sha256'],allow_fixture=True,
                backend='rust',native_executable=native_executable)
            cleanup.callback(self._projector.close)
            cleanup.pop_all()

    def _weights(self,snapshot,now,elapsed):
        if self._closed or self._closing:raise RuntimeError('monitor region is closed or closing')
        if self._cycle_evidence is None:
            if type(elapsed) not in (int,float) or elapsed!=self.manifest['phase_index']/20:
                raise ValueError('no prepared monitor response for this phase')
        else:
            # Only the public loader can attach the complete, source-bound
            # cycle evidence. All lighting/context/freshness checks below stay.
            self._cycle_evidence.phase_index(elapsed)
        plan=render_plan(snapshot,now)
        if response_key(snapshot,now,self.manifest['wardrobe_pose'])!=self.manifest['geometry_sha256']:
            raise ValueError('monitor room combination changed')
        states=[plan['observations'][channel]['value'] for channel in LIGHT_CHANNELS]
        if any(value not in ('on','off') for value in states):
            raise ValueError('unknown lamp response is not qualified for this monitor')
        mask=sum(1<<index for index,value in enumerate(states) if value=='on')
        return response_weights(mask,plan['observations']['cheerlights.color']['value'])

    def prepare(self,snapshot,now,elapsed):
        weights=self._weights(snapshot,now,elapsed);key=weights.tobytes()
        if self._cached is not None and self._cached.weights==key:
            self.stats['cache_hits']+=1;return self._cached
        active=np.flatnonzero(weights)
        linear=self._sum.accumulate(np.zeros(self.arrays['planes'].shape[1:],np.float64),len(active),
            ((0,0,float(weights[index]),self.arrays['planes'][index]) for index in active))
        count=self.manifest['count'];_,_,width,height=self.manifest['footprint']
        useful=linear.reshape(-1,3)[:count*2+width*height]
        if (not np.isfinite(useful).all() or np.any(useful[:count]<0)
                or np.any(useful[count*2:]<0) or np.any(useful[:count]>65504)
                or np.any(useful[count*2:]>65504)):
            raise ValueError('unqualified monitor lighting response')
        # The accumulator returns owned writable storage. Preparation publishes
        # detached bytes so neither a caller nor another thread can mutate it.
        linear=np.frombuffer(linear.astype('<f8',copy=False).tobytes(),'<f8').reshape(linear.shape)
        prepared=PreparedMonitorLighting(self._owner,key,linear)
        self._cached=prepared;self.stats['preparations']+=1
        return prepared

    def render(self,texture,snapshot,now,elapsed,*,prepared):
        key=self._weights(snapshot,now,elapsed).tobytes()
        if (type(prepared) is not PreparedMonitorLighting or prepared.owner is not self._owner
                or prepared.weights!=key):raise ValueError('current owned prepared monitor lighting required')
        # Memoize the numerical sampler inputs, not an observation or phase.
        # _weights above STILL admits this exact source/context/phase/lifetime
        # on every request. Complete-cycle reuse exists only through the public
        # loader's source-bound coefficient-invariance proof; no phase wrapping
        # or old artwork is introduced by this one-entry cache.
        cacheable=(type(texture) is np.ndarray and texture.dtype==np.uint8
                   and texture.shape==(360,640,3) and texture.flags.c_contiguous
                   and not texture.flags.writeable)
        texture_key=_sha(memoryview(texture).cast('B')) if cacheable else None
        cached=self._render_cached
        if cacheable and cached is not None and cached[0] is prepared and cached[1]==texture_key:
            self.stats['frames']+=1
            self.stats['render_cache_hits']+=1
            return cached[2]
        count=self.manifest['count'];_,_,width,height=self.manifest['footprint']
        values=prepared.linear.reshape(-1,3)
        response=self._native.render(texture,base=values[:count],coefficient=values[count:count*2])
        footprint=values[count*2:count*2+height*width].reshape(height,width,3).astype(np.float16)
        footprint[self._y,self._x]=response[self._included].astype(np.float16)
        output=self._projector.project_region(footprint,scene_sha256=self.manifest['scene_sha256'],
            backend_sha256=self.manifest['backend_sha256'])
        if cacheable:
            output=np.frombuffer(output.tobytes(),dtype=output.dtype).reshape(output.shape)
            self._render_cached=(prepared,texture_key,output)
        else:
            self._render_cached=None
        self.stats['frames']+=1
        return output

    def close(self):
        if self._closed:return
        self._closing=True
        failures=[]
        for component in (self._projector,self._native,self._sum):
            if component is not None:
                try:component.close()
                except Exception:failures.append(True)
        if failures:raise RuntimeError('native monitor cleanup incomplete; ownership retained')
        self._closed=True;self._cached=None;self._render_cached=None

    def __enter__(self):return self
    def __exit__(self,*_):self.close()


def load_monitor_light(path,*,expected_scene,expected_geometry,expected_backend,
                       expected_manifest_sha256,native_executable,max_asset_bytes,allow_fixture=False,
                       cycle_path=None,expected_cycle_sha256=None):
    if (allow_fixture is not True or not all(_digest(value) for value in
            (expected_scene,expected_geometry,expected_backend,expected_manifest_sha256))
            or native_executable is None or not Path(native_executable).is_absolute()
            or type(max_asset_bytes) is not int or max_asset_bytes<=0):
        raise ValueError('explicit source-bound offline native monitor configuration required')
    if ((cycle_path is None)!=(expected_cycle_sha256 is None)
            or cycle_path is not None and not _digest(expected_cycle_sha256)):
        raise ValueError('cycle file and pinned identity are required together')
    path=Path(path)
    if path.parent.is_symlink():raise ValueError('monitor asset directory symlink refused')
    raw=_read(path,min(max_asset_bytes,64*1024))
    if _sha(raw)!=expected_manifest_sha256:raise ValueError('monitor asset configuration changed')
    manifest=_json(raw)
    _fields(manifest,'schema kind synthetic_fixture scene_sha256 geometry_sha256 backend_sha256 graphics '
        'phase_index wardrobe_pose count packed_width packed_height footprint source arrays qualification_sha256')
    if (type(manifest['schema']) is not int or manifest['schema']!=1
            or manifest['kind']!='ambient-room-native-monitor-light-assets' or manifest['synthetic_fixture'] is not True
            or manifest['scene_sha256']!=expected_scene or manifest['geometry_sha256']!=expected_geometry
            or manifest['backend_sha256']!=expected_backend or not _digest(manifest['qualification_sha256'])
            or type(manifest['graphics']) is not dict or not manifest['graphics']
            or _sha(json.dumps(manifest['graphics'],sort_keys=True,separators=(',',':'),allow_nan=False).encode())!=expected_backend
            or type(manifest['phase_index']) is not int or manifest['phase_index']!=0
            or manifest['wardrobe_pose'] not in ('open','closed')
            or any(type(manifest[key]) is not int for key in ('count','packed_width','packed_height'))
            or not 1<=manifest['count']<=1024*1024 or not 1<=manifest['packed_width']<=1920
            or not 1<=manifest['packed_height']<=32
            or type(manifest['footprint']) is not list or len(manifest['footprint'])!=4
            or any(type(value) is not int for value in manifest['footprint'])):
        raise ValueError('exact captured monitor scene/context/backend/phase required')
    _,source=bound_asset(manifest['source'],path.parent,max_asset_bytes)
    if _sha(source)!=expected_scene:raise ValueError('actual prepared monitor source changed')
    cases=validate_monitor_qualification(_read(path.parent/'qualification.json',64*1024),
        manifest['qualification_sha256'],expected_scene)
    cycle_evidence=None
    if cycle_path is not None:
        from room_monitor_cycle import load_monitor_cycle
        cycle_evidence=load_monitor_cycle(cycle_path,expected_sha256=expected_cycle_sha256,
            baseline_sha256=expected_manifest_sha256,expected_scene=expected_scene,
            expected_geometry=expected_geometry,expected_backend=expected_backend,
            case_ids=cases,max_metadata_bytes=max_asset_bytes)
    count=manifest['count'];width=manifest['packed_width'];height=manifest['packed_height']
    specs={'planes':((28,height,width,3),'<f4'),'u':((count,),'<f4'),'v':((count,),'<f4'),
        'lod':((count,),'<f4'),'transfer':((256,),'<f8'),'x':((count,),'<i4'),'y':((count,),'<i4'),
        'projection':((48,74,4),'<f4')}
    _fields(manifest['arrays'],' '.join(specs))
    sizes={name:int(np.prod(shape))*np.dtype(dtype).itemsize for name,(shape,dtype) in specs.items()}
    metadata_bytes=0 if cycle_evidence is None else cycle_evidence.metadata_bytes
    if sum(sizes.values())+metadata_bytes>max_asset_bytes:raise ValueError('monitor response exceeds payload allowance')
    arrays={}
    for name,(shape,dtype) in specs.items():
        _,data=bound_asset(manifest['arrays'][name],path.parent,sizes[name])
        if len(data)!=sizes[name]:raise ValueError('exact monitor response array size required')
        arrays[name]=np.frombuffer(data,dtype=dtype).reshape(shape)
        if not np.isfinite(arrays[name]).all():raise ValueError('finite monitor response arrays required')
    return MonitorLightRegion(manifest,arrays,asset_sha256=_sha(raw),native_executable=native_executable,
                             cycle_evidence=cycle_evidence)
