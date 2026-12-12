# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Explicit offline native-motion configuration, not production admission.

No credentials, network or live observation source. Fixed synthetic values get
one90-second wire lifetime at loading, never refreshed from cached observations.
Optional tall-lamp status parts retain exact source/backend/context admission.
Optional prepared player parts retain their exact room/phase restriction.
"""
from contextlib import ExitStack
import copy
import datetime
from pathlib import Path
import time

from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_motion_lighting import MotionLightResponse
from room_light_response import response_key
from room_native_runtime import NativeRoomRenderer
from room_state import VALUES, MAX_AGE, record


class OfflineRoomObserver:
    def __init__(self, snapshot):
        self._snapshot = copy.deepcopy(snapshot)
        self._started = self._closed = False

    def start(self):
        if self._started or self._closed:
            raise RuntimeError('offline observation session cannot restart')
        self._started = True

    def snapshot(self):
        return copy.deepcopy(self._snapshot) if self._started and not self._closed else {'schema':1,'records':[]}

    def close(self):self._closed = True


def inspect_offline_runtime(path, raw, *, native_executable, max_asset_bytes, now=None,
                            expected_size=(1920,1080)):
    """Validate config/source bindings without allocating native workers."""
    path = Path(path)
    if path.parent.is_symlink():raise ValueError('configuration directory symlink refused')
    config = _json(raw)
    fields='schema kind synthetic_fixture source scene_sha256 geometry_sha256 motion reference wardrobe_pose values'
    if type(config) is dict:
        for optional in ('status','player','lighting_player'):
            if optional in config:fields+=' '+optional
    _fields(config,fields)
    if 'player' in config and 'lighting_player' in config:
        raise ValueError('select exactly one admitted monitor implementation')
    if (type(config['schema']) is not int or config['schema'] != 1
            or config['kind'] != 'ambient-room-native-offline-runtime'
            or config['synthetic_fixture'] is not True
            or not _digest(config['scene_sha256']) or not _digest(config['geometry_sha256'])
            or config['wardrobe_pose'] not in ('open','closed')
            or type(config['values']) is not list or len(config['values']) != len(VALUES)
            or type(max_asset_bytes) is not int or max_asset_bytes <= 0):
        raise ValueError('explicit bounded native offline fixture configuration required')
    def asset(value):
        if type(value) is not str or not value or '\0' in value:
            raise ValueError('plain explicit local asset path required')
        result = Path(value)
        result = result if result.is_absolute() else path.parent/result
        if result.parent.is_symlink():raise ValueError('asset directory symlink refused')
        return result
    source = asset(config['source'])
    if _sha(_read(source,max_asset_bytes)) != config['scene_sha256']:
        raise ValueError('actual native scene source changed')
    bound = {}
    for kind in ('motion','reference'):
        row = config[kind]
        _fields(row,'file sha256')
        if not _digest(row['sha256']):raise ValueError('explicit asset manifest digest required')
        target = asset(row['file'])
        if _sha(_read(target,min(max_asset_bytes,1024*1024))) != row['sha256']:
            raise ValueError('native asset manifest changed')
        bound[kind] = target
    instant = round(time.time()*1000) if now is None else now
    if type(instant) is not int:raise ValueError('integer synthetic fixture clock required')
    stamp = datetime.datetime.fromtimestamp(instant/1000,datetime.timezone.utc).isoformat(
        timespec='milliseconds').replace('+00:00','Z')
    records, seen = [], set()
    for value in config['values']:
        if type(value) is not dict or set(value)-{'schema','channel','source','value','progress','unit'}:
            raise ValueError('plain synthetic values without supplied freshness required')
        candidate = record({**value,'observed_at':stamp,'expires_at':instant+MAX_AGE},instant)
        if candidate is None or candidate['channel'] in seen:
            raise ValueError('all18 unique typed synthetic observations required')
        seen.add(candidate['channel']);records.append(candidate)
    if seen != set(VALUES):raise ValueError('all18 room inputs required')
    snapshot = {'schema':1,'records':records}
    # Lights and CheerLights are parameters of this response basis; pets,
    # modes, wardrobe and the other room inputs select its exact context.
    # Reject a mismatched combination before loading assets or starting Rust.
    if response_key(snapshot,instant,config['wardrobe_pose']) != config['geometry_sha256']:
        raise ValueError('configured room combination has no matching prepared context')
    if any(key in config for key in ('status','player','lighting_player')) and expected_size!=(1920,1080):
        raise ValueError('screen/status overlays require the exact1080p camera')
    return path, config, snapshot, bound


def build_offline_runtime(inspected, *, native_executable, max_asset_bytes, expected_size):
    path, config, snapshot, bound = inspected
    with ExitStack() as cleanup:
        status=None
        if 'status' in config:
            from room_native_status_config import load_status_parts
            status=load_status_parts(config['status'],path.parent,
                expected_scene=config['scene_sha256'],expected_geometry=config['geometry_sha256'],
                native_executable=native_executable,max_asset_bytes=max_asset_bytes)
            cleanup.callback(status.projector.close)
            cleanup.callback(status.motion.close)
        player=None
        if 'player' in config:
            from room_native_player_config import load_player_parts
            player=load_player_parts(config['player'],path.parent,
                expected_scene=config['scene_sha256'],expected_geometry=config['geometry_sha256'],
                snapshot=snapshot,native_executable=native_executable,max_asset_bytes=max_asset_bytes)
            cleanup.callback(player.artwork.close)
            cleanup.callback(player.screen._projector.close)
            cleanup.callback(player.screen._sampler.close)
        lighting_player=None
        if 'lighting_player' in config:
            from room_native_lighting_player_config import load_lighting_player_parts
            lighting_player=load_lighting_player_parts(config['lighting_player'],path.parent,
                expected_scene=config['scene_sha256'],expected_geometry=config['geometry_sha256'],
                native_executable=native_executable,max_asset_bytes=max_asset_bytes)
            cleanup.callback(lighting_player.artwork.close)
            cleanup.callback(lighting_player.region.close)
        motion = MotionLightResponse(bound['motion'],bound['reference'],
            expected_manifest_sha256=config['motion']['sha256'],expected_scene=config['scene_sha256'],
            expected_geometry=config['geometry_sha256'],max_asset_bytes=max_asset_bytes,
            expected_size=expected_size,allow_fixture=True,native_executable=native_executable)
        cleanup.callback(motion.close)
        runtime = NativeRoomRenderer(motion,expected_scene=config['scene_sha256'],
            wardrobe_pose=config['wardrobe_pose'],native_executable=native_executable,
            max_asset_bytes=max_asset_bytes,status=status,player=player,
            lighting_player=lighting_player,allow_fixture=True)
        cleanup.pop_all()
    return runtime, snapshot


def load_offline_runtime(path, *, native_executable, max_asset_bytes, now=None,
                         expected_size=(1920,1080), expected_config_sha256=None):
    """Load a single graph or an explicit source-bound offline context catalog.

    Catalogs preserve the existing synthetic/offline boundary. A selected member
    is revalidated at activation; no source alias or Python fallback is admitted.
    """
    path=Path(path)
    if path.parent.is_symlink():raise ValueError('configuration directory symlink refused')
    raw=_read(path,64*1024)
    if expected_config_sha256 is not None and (not _digest(expected_config_sha256)
            or _sha(raw)!=expected_config_sha256):
        raise ValueError('native context configuration changed')
    config=_json(raw)
    if type(config) is dict and config.get('kind')=='ambient-room-native-offline-contexts':
        from room_native_contexts import load_offline_contexts
        return load_offline_contexts(path,config,native_executable=native_executable,
            max_asset_bytes=max_asset_bytes,now=now,expected_size=expected_size)
    inspected=inspect_offline_runtime(path,raw,native_executable=native_executable,
        max_asset_bytes=max_asset_bytes,now=now,expected_size=expected_size)
    return build_offline_runtime(inspected,native_executable=native_executable,
        max_asset_bytes=max_asset_bytes,expected_size=expected_size)
