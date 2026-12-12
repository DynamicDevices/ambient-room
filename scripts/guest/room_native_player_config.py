# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Load exact-phase diagnostic native player parts, not a continuous atlas.

No artwork creation, network, audio generation or production admission. The
existing renderer still rejects another room/lighting/phase context rather than
substituting a captured screen. Caller owns the returned native parts.
"""
from contextlib import ExitStack
import json
from pathlib import Path

import numpy as np

from room_animation_assets import _digest, _fields, _json, _sha
from room_monitor_projector import MonitorProjector
from room_monitor_screen import MonitorScreenRenderer
from room_monitor_texture import MonitorTextureSampler
from room_canonical_monitor import CanonicalMonitorTextureSampler
from room_native_runtime import PlayerParts
from room_native_status_config import bound_asset
from room_player_artwork import PreparedPlayerArtwork
from room_player_renderer import monitor_context_digest


def load_player_parts(row,directory,*,expected_scene,expected_geometry,snapshot,
                      native_executable,max_asset_bytes):
    if (not _digest(expected_scene) or not _digest(expected_geometry)
            or type(max_asset_bytes) is not int or max_asset_bytes<=0
            or native_executable is None or not Path(native_executable).is_absolute()):
        raise ValueError('source-bound bounded native player configuration required')
    path,raw=bound_asset(row,directory,min(max_asset_bytes,64*1024))
    manifest=_json(raw)
    _fields(manifest,'schema kind synthetic_fixture scene_sha256 geometry_sha256 '
            'backend_sha256 graphics context_sha256 seconds count arrays artwork player_source_sha256'
            + (' mip_mode' if type(manifest) is dict and 'mip_mode' in manifest else ''))
    mip_mode=manifest.get('mip_mode','gpu')
    if type(mip_mode) is not str or mip_mode not in ('gpu','canonical'):
        raise ValueError('explicit known native player mip mode required')
    if (type(manifest['schema']) is not int or manifest['schema']!=1
            or manifest['kind']!='ambient-room-native-player-assets'
            or manifest['synthetic_fixture'] is not True
            or manifest['scene_sha256']!=expected_scene or manifest['geometry_sha256']!=expected_geometry
            or not _digest(manifest['backend_sha256']) or not _digest(manifest['context_sha256'])
            or not _digest(manifest['player_source_sha256'])
            or type(manifest['graphics']) is not dict or not manifest['graphics']
            or _sha(json.dumps(manifest['graphics'],sort_keys=True,separators=(',',':'),
                               allow_nan=False).encode())!=manifest['backend_sha256']
            or type(manifest['count']) is not int or not 1<=manifest['count']<=1024*1024
            or type(snapshot) is not dict or set(snapshot)!={'schema','records'}
            or type(snapshot['schema']) is not int or snapshot['schema']!=1
            or monitor_context_digest(snapshot['records'],manifest['seconds'])!=manifest['context_sha256']):
        raise ValueError('exact diagnostic player source/room/phase/backend required')
    count=manifest['count']
    specs={'u':((count,),'<f4'),'v':((count,),'<f4'),'lod':((count,),'<f4'),
           'base':((count,3),'<f4'),'coefficient':((count,3),'<f4'),
           'transfer':((256,),'<f8'),'x':((count,),'<i4'),'y':((count,),'<i4'),
           'black_cube':((1024,1024,3),'<f2'),'projection':((48,74,4),'<f4')}
    _fields(manifest['arrays'],' '.join(specs))
    sizes={name:int(np.prod(shape))*np.dtype(dtype).itemsize for name,(shape,dtype) in specs.items()}
    if sum(sizes.values())>max_asset_bytes:
        raise ValueError('prepared player arrays exceed payload allowance')
    arrays={}
    for name,(shape,dtype) in specs.items():
        _,data=bound_asset(manifest['arrays'][name],path.parent,sizes[name])
        if len(data)!=sizes[name]:raise ValueError('exact native player array size required')
        arrays[name]=np.frombuffer(data,dtype=dtype).reshape(shape)
    art_path,art_raw=bound_asset(manifest['artwork'],path.parent,max_asset_bytes)
    bindings=dict(scene_sha256=expected_scene,backend_sha256=manifest['backend_sha256'],
                  context_sha256=manifest['context_sha256'])
    with ExitStack() as cleanup:
        artwork=PreparedPlayerArtwork(art_path.parent,_json(art_raw),
            player_source_sha256=manifest['player_source_sha256'],allow_fixture=True)
        cleanup.callback(artwork.close)
        projector=MonitorProjector(arrays['projection'],scene_sha256=expected_scene,
            backend_sha256=manifest['backend_sha256'],allow_fixture=True,native_executable=native_executable)
        cleanup.callback(projector.close)
        sampler_class=CanonicalMonitorTextureSampler if mip_mode=='canonical' else MonitorTextureSampler
        sampler=sampler_class(*(arrays[name] for name in ('u','v','lod','base','coefficient','transfer')),
            **bindings,allow_fixture=True,native_executable=native_executable)
        cleanup.callback(sampler.close)
        screen=MonitorScreenRenderer(sampler,projector,arrays['black_cube'],arrays['x'],arrays['y'],
            **bindings,allow_fixture=True)
        parts=PlayerParts(screen,artwork)
        cleanup.pop_all()
        return parts
