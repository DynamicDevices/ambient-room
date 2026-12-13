# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Load source-bound lighting/player parts for the explicit offline graph.

No production admission, room-context alias, networking or artwork generation.
All component workers are started/stopped later by NativeRoomRenderer.
"""
from contextlib import ExitStack
from pathlib import Path

from room_animation_assets import _digest, _fields, _json
from room_monitor_light import load_monitor_light
from room_native_runtime import LightingPlayerParts
from room_native_status_config import bound_asset
from room_player_artwork import PreparedPlayerArtwork


def load_lighting_player_parts(row, directory, *, expected_scene, expected_geometry,
                               native_executable, max_asset_bytes):
    if (not _digest(expected_scene) or not _digest(expected_geometry)
            or type(max_asset_bytes) is not int or max_asset_bytes <= 0
            or native_executable is None or not Path(native_executable).is_absolute()):
        raise ValueError('source-bound bounded native lighting player configuration required')
    path, raw = bound_asset(row, directory, min(max_asset_bytes, 64*1024))
    manifest = _json(raw)
    _fields(manifest, 'schema kind synthetic_fixture scene_sha256 geometry_sha256 '
                     'backend_sha256 player_source_sha256 monitor artwork'
                     + (' cycle' if type(manifest) is dict and 'cycle' in manifest else ''))
    if (type(manifest['schema']) is not int or manifest['schema'] != 1
            or manifest['kind'] != 'ambient-room-native-lighting-player-assets'
            or manifest['synthetic_fixture'] is not True
            or manifest['scene_sha256'] != expected_scene
            or manifest['geometry_sha256'] != expected_geometry
            or not _digest(manifest['backend_sha256'])
            or not _digest(manifest['player_source_sha256'])):
        raise ValueError('exact diagnostic lighting player source/context required')
    monitor_path, _ = bound_asset(manifest['monitor'], path.parent, min(max_asset_bytes, 64*1024))
    cycle_path=None
    if 'cycle' in manifest:
        cycle_path,_=bound_asset(manifest['cycle'],path.parent,min(max_asset_bytes,128*1024))
    art_path, art_raw = bound_asset(manifest['artwork'], path.parent, min(max_asset_bytes, 1024*1024))
    with ExitStack() as cleanup:
        artwork = PreparedPlayerArtwork(art_path.parent, _json(art_raw),
            player_source_sha256=manifest['player_source_sha256'], allow_fixture=True)
        cleanup.callback(artwork.close)
        region = load_monitor_light(monitor_path, expected_scene=expected_scene,
            expected_geometry=expected_geometry, expected_backend=manifest['backend_sha256'],
            expected_manifest_sha256=manifest['monitor']['sha256'],
            native_executable=native_executable, max_asset_bytes=max_asset_bytes, allow_fixture=True,
            cycle_path=cycle_path,expected_cycle_sha256=None if cycle_path is None else manifest['cycle']['sha256'])
        cleanup.callback(region.close)
        parts = LightingPlayerParts(region, artwork)
        cleanup.pop_all()
        return parts
