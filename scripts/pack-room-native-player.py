#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Package and test exact-context native player files; no encoder/deployment."""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import signal
import sys
import tempfile

import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent / 'guest'))
from room_animation_assets import _json, _read
from room_compositor import display_rgb
from room_light_response import response_key
from room_native_player_config import load_player_parts
from room_player_artwork import player_artwork_key
from room_player_renderer import monitor_context_digest

NOW = 1796958000000


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def neutral_artwork(raw):
    with Image.open(io.BytesIO(raw)) as image:
        if image.format != 'PNG' or image.size != (640, 360):
            raise ValueError('exact prepared source PNG required')
        pixels = np.array(image.convert('RGBA'))
    if not np.all(pixels[:, :, 3] == 255):
        raise ValueError('opaque prepared artwork required')
    pixels[22:28, 600:610, :3] = [90, 98, 107]
    output = io.BytesIO()
    Image.fromarray(pixels).save(output, format='PNG')
    return output.getvalue()


def pack(capture, parent, native, *, wardrobe_pose, max_asset_bytes):
    if (wardrobe_pose not in ('open', 'closed') or type(max_asset_bytes) is not int
            or max_asset_bytes <= 0 or not native.is_absolute()):
        raise ValueError('explicit native path, pose and asset allowance required')
    native_sha = sha(native.read_bytes())
    capture = capture.resolve(strict=True)
    raw = _read(capture / 'sampling.json', 16384)
    source = _json(raw)
    if (source.get('artwork_origin') != 'original-source-prepared-bytes'
            or source.get('mip_mode') != 'canonical' or source.get('complete') is not True):
        raise ValueError('complete original-byte canonical capture required')
    player_source = _read(capture / 'room-player-display.js', max_asset_bytes)
    if sha(player_source) != source.get('player_source_sha256'):
        raise ValueError('prepared player source identity mismatch')
    snapshot = {'schema': 1, 'records': [{**row, 'observed_at': '2026-12-11T03:00:00.000Z',
                 'expires_at': NOW + 90000} for row in source['values']]}
    geometry = response_key(snapshot, NOW, wardrobe_pose)
    checker = Path(__file__).with_name('check-room-monitor-sampling.py')
    checker_sha = sha(checker.read_bytes())
    spec = importlib.util.spec_from_file_location('player_pack_check', checker)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    results, arrays = [], None
    for kind in ('player', 'player-held'):
        result = module.check(capture, kind, native_executable=native, collect_assets=True)
        collected = result.pop('_assets')
        if arrays is None:
            arrays = collected
        elif collected != arrays:
            raise ValueError('reference pair must share exact sampling arrays')
        results.append(result)
    directory = Path(tempfile.mkdtemp(prefix='native-player-', dir=parent))
    def asset(name, payload):
        with (directory / name).open('xb') as output:
            output.write(payload)
        return {'file': name, 'sha256': sha(payload)}
    def capture_bytes(name, digest, limit):
        payload = _read(capture / name, limit)
        if sha(payload) != digest:
            raise ValueError('capture input changed during packaging')
        return payload
    asset('room-player-display.js', player_source)
    art_records = []
    for index, (kind, field) in enumerate((('player', 'playback'), ('player-held', 'held_playback'))):
        row = next(row for row in source['records'] if row['kind'] == kind)
        if row.get('texture_sha256') != results[index]['texture_sha256']:
            raise ValueError('exact measured prepared PNG binding required')
        png = capture_bytes(kind + '-texture.png', row['texture_sha256'], max_asset_bytes)
        key = player_artwork_key(source[field])
        neutral = neutral_artwork(png)
        item = asset(sha(key.encode()) + '.png', neutral)
        art_records.append({'key': key, **item, 'bytes': len(neutral)})
    art_manifest = {'schema': 1, 'kind': 'ambient-room-prepared-player-artwork',
        'prepared_only': True, 'colour_policy': 'neutral-only', 'width': 640, 'height': 360,
        'player_source_sha256': sha(player_source), 'records': art_records,
        'credit': 'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'}
    art_row = asset('artwork.json', json.dumps(art_manifest).encode())
    array_rows = {name: asset(name + '.bin', payload) for name, payload in arrays.items()}
    manifest = {'schema': 1, 'kind': 'ambient-room-native-player-assets', 'synthetic_fixture': True,
        'scene_sha256': source['scene_sha256'], 'geometry_sha256': geometry,
        'backend_sha256': sha(json.dumps(source['graphics'], sort_keys=True, separators=(',', ':')).encode()),
        'graphics': source['graphics'], 'context_sha256': monitor_context_digest(snapshot['records'], source['seconds']),
        'seconds': source['seconds'], 'count': len(arrays['u']) // 4, 'arrays': array_rows,
        'artwork': art_row, 'player_source_sha256': sha(player_source), 'mip_mode': 'canonical'}
    row = asset('player.json', json.dumps(manifest).encode())
    parts = load_player_parts(row, directory, expected_scene=manifest['scene_sha256'],
        expected_geometry=geometry, snapshot=snapshot, native_executable=native,
        max_asset_bytes=max_asset_bytes)
    children = [parts.screen._sampler._native.process, parts.screen._projector._native.process]
    colour = next(value['value'] for value in source['values'] if value['channel'] == 'cheerlights.color')
    checks = []
    try:
        for kind, field in (('player', 'playback'), ('player-held', 'held_playback')):
            pixels = parts.artwork.texture(source[field], cheerlights_color=colour if colour.startswith('#') else None)
            record = next(record for record in source['records'] if record['kind'] == kind)
            original_raw = capture_bytes(kind + '-original.rgba8', record['original_rgba_sha256'], 640 * 360 * 4)
            original = np.frombuffer(original_raw, np.uint8).reshape(360, 640, 4)[:, :, :3]
            if not np.array_equal(pixels, original):
                raise ValueError('file-loaded artwork differs from original GPU input')
            output = parts.screen.render(pixels, scene_sha256=manifest['scene_sha256'],
                backend_sha256=manifest['backend_sha256'], context_sha256=manifest['context_sha256'])
            reference = np.frombuffer(capture_bytes(kind + '-spherical.rgba16', record['spherical_sha256'],
                                     1920 * 1080 * 8), '<f2').reshape(1080, 1920, 4)
            error = np.abs(display_rgb(output).astype(np.int16) - display_rgb(reference[530:578, 468:542, :3].astype(np.float32)).astype(np.int16))
            if error.max() > 1:
                raise ValueError('file-loaded player exceeds original reference tolerance')
            checks.append({'kind': kind, 'maximum_display_error': int(error.max()), 'original_pixels_equal': True})
    finally:
        parts.artwork.close(); parts.screen._sampler.close(); parts.screen._projector.close()
    if any(child.returncode != 0 for child in children):
        raise ValueError('native packed-player workers did not close normally')
    if (_read(capture / 'sampling.json', 16384) != raw or sha(native.read_bytes()) != native_sha
            or sha(checker.read_bytes()) != checker_sha):
        raise ValueError('capture/native/checker changed during packaging')
    receipt = {'complete': True, 'kind': 'ambient-room-packed-native-player-check',
        'capture': str(capture), 'capture_manifest_sha256': sha(raw), 'native_sha256': native_sha,
        'checker_sha256': checker_sha, 'directory': str(directory), 'player': row,
        'scene_sha256': manifest['scene_sha256'], 'geometry_sha256': geometry, 'snapshot': snapshot,
        'checks': checks, 'reference_results': results, 'children_closed': True,
        'continuous_player_qualified': False, 'full_room_qualified': False, 'live_acceptance': False}
    asset('pack-check.json', json.dumps(receipt, indent=2).encode())
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path); parser.add_argument('output_parent', type=Path)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--wardrobe-pose', choices=('open', 'closed'), required=True)
    parser.add_argument('--max-asset-bytes', type=int, required=True)
    args = parser.parse_args()
    signal.alarm(180)
    receipt = pack(args.capture, args.output_parent, args.native, wardrobe_pose=args.wardrobe_pose,
                   max_asset_bytes=args.max_asset_bytes)
    signal.alarm(0)
    print(json.dumps({key: receipt[key] for key in ('directory', 'complete', 'checks', 'children_closed')}))
