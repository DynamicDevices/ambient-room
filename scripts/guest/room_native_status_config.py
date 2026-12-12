# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Load source-bound diagnostic tall-lamp status parts, not live admission.

Raw half-float layers and float32 sampling weights are bounded and hashed before
decoding. This envelope binds prepared data, not its visual qualification.
Only the existing measured camera/region is supported. No network or capture.
"""
from contextlib import ExitStack
import json
from pathlib import Path

import numpy as np

from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_native_runtime import StatusParts
from room_region_motion import LinearRegionMotionResponse
from room_status_cube import CubeStatusRenderer, CubeStatusProjector


def bound_asset(row, directory, limit):
    """Return the path and the exact hashed bytes from one no-follow read."""
    _fields(row,'file sha256')
    if (type(row['file']) is not str or not row['file'] or '\0' in row['file']
            or not _digest(row['sha256'])):
        raise ValueError('explicit local asset path and digest required')
    path=Path(row['file'])
    if not path.is_absolute():path=Path(directory)/path
    if path.parent.is_symlink():raise ValueError('asset directory symlink refused')
    raw=_read(path,limit)
    if _sha(raw)!=row['sha256']:raise ValueError('native status asset changed')
    return path,raw


def load_status_parts(row, directory, *, expected_scene, expected_geometry,
                      native_executable, max_asset_bytes):
    """Transfer region/projector ownership to the caller only on success."""
    if (not _digest(expected_scene) or not _digest(expected_geometry)
            or type(max_asset_bytes) is not int or max_asset_bytes<=0
            or native_executable is None or not Path(native_executable).is_absolute()):
        raise ValueError('source-bound bounded native status configuration required')
    path,raw=bound_asset(row,directory,min(max_asset_bytes,64*1024))
    manifest=_json(raw)
    _fields(manifest,'schema kind synthetic_fixture scene_sha256 geometry_sha256 '
            'backend_sha256 graphics motion reference unknown unavailable projection')
    if (type(manifest['schema']) is not int or manifest['schema']!=1
            or manifest['kind']!='ambient-room-native-status-assets'
            or manifest['synthetic_fixture'] is not True
            or manifest['scene_sha256']!=expected_scene
            or manifest['geometry_sha256']!=expected_geometry
            or type(manifest['graphics']) is not dict or not manifest['graphics']
            or not _digest(manifest['backend_sha256'])
            or _sha(json.dumps(manifest['graphics'],sort_keys=True,separators=(',',':'),
                               allow_nan=False).encode())!=manifest['backend_sha256']):
        raise ValueError('exact diagnostic status scene/context/backend required')
    assets={}
    for kind in ('motion','reference'):
        assets[kind],_=bound_asset(manifest[kind],path.parent,min(max_asset_bytes,1024*1024))
    arrays={}
    for kind,shape,dtype in (('unknown',(90,210,4),'<f2'),
                             ('unavailable',(90,210,4),'<f2'),
                             ('projection',(33,106,4),'<f4')):
        size=int(np.prod(shape))*np.dtype(dtype).itemsize
        _,data=bound_asset(manifest[kind],path.parent,min(max_asset_bytes,size))
        if len(data)!=size:raise ValueError('exact native status array size required')
        arrays[kind]=np.frombuffer(data,dtype=dtype).reshape(shape)
    layers=CubeStatusRenderer(arrays['unknown'],arrays['unavailable'],
        scene_sha256=expected_scene,geometry_sha256=expected_geometry,allow_fixture=True)
    with ExitStack() as cleanup:
        projector=CubeStatusProjector(arrays['projection'],scene_sha256=expected_scene,
            backend_sha256=manifest['backend_sha256'],allow_fixture=True,
            native_executable=native_executable)
        cleanup.callback(projector.close)
        motion=LinearRegionMotionResponse(assets['motion'],assets['reference'],
            expected_manifest_sha256=manifest['motion']['sha256'],expected_scene=expected_scene,
            expected_geometry=expected_geometry,max_asset_bytes=max_asset_bytes,
            allow_fixture=True,native_executable=native_executable)
        cleanup.callback(motion.close)
        if not motion.complete_cycle or tuple(motion._phases)!=tuple(range(320)):
            raise ValueError('complete ordered status-region motion cycle required')
        parts=StatusParts(motion,layers,projector,manifest['backend_sha256'])
        cleanup.pop_all()
        return parts
