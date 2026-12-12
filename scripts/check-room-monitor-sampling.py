#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Finite native filtering comparison. Reports errors, never claims acceptance."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from contextlib import ExitStack

import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent / 'guest'))
from room_compositor import display_rgb
from room_monitor_projector import MonitorProjector
from room_monitor_texture import MonitorTextureSampler
from room_canonical_monitor import CanonicalMonitorTextureSampler
from room_monitor_mips import monitor_mip_bytes
from room_monitor_screen import MonitorScreenRenderer
from room_player_renderer import PlayerRoomRenderer, monitor_context_digest


def linear(value):
    return np.where(value <= .04045, value / 12.92, ((value + .055) / 1.055) ** 2.4)


def encoded(value):
    return np.where(value <= .0031308, value * 12.92, 1.055 * value ** (1 / 2.4) - .055)


def sample(image, u, v):
    h, w, _ = image.shape
    x, y = np.clip(u * w - .5, 0, w - 1), np.clip(v * h - .5, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    ax, ay = (x - x0)[:, None], (y - y0)[:, None]
    return ((image[y0, x0] * (1 - ax) + image[y0, x1] * ax) * (1 - ay)
            + (image[y1, x0] * (1 - ax) + image[y1, x1] * ax) * ay)


def owned_file(files, path, exact=None):
    handle = files.enter_context(os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb'))
    details = os.fstat(handle.fileno())
    if not stat.S_ISREG(details.st_mode) or exact is not None and details.st_size != exact:
        raise ValueError('regular exact-size diagnostic file required')
    return handle


def verify_original_pixels(files, root, manifest, player_record, player_kind, texture_bytes):
    origin = manifest.get('artwork_origin', 'browser-canvas-export')
    if origin not in ('browser-canvas-export', 'original-source-prepared-bytes'):
        raise ValueError('known artwork origin required')
    if origin != 'original-source-prepared-bytes':
        return False
    if manifest.get('mip_mode') not in ('gpu', 'canonical'):
        raise ValueError('known prepared mip mode required')
    name = player_kind + '-original.rgba8'
    if player_record.get('original_rgba_file') != name:
        raise ValueError('exact prepared source pixels required')
    rgba = owned_file(files, root / name, 640 * 360 * 4).read()
    if hashlib.sha256(rgba).hexdigest() != player_record.get('original_rgba_sha256'):
        raise ValueError('prepared source pixel digest mismatch')
    original = np.frombuffer(rgba, np.uint8).reshape(360, 640, 4)
    if not np.all(original[:, :, 3] == 255) or not np.array_equal(original[:, :, :3], texture_bytes):
        raise ValueError('original prepared pixels differ from saved PNG')
    return True


def check(root, player_kind='player', artwork=None, *, native_executable=None, collect_assets=False):
    if type(collect_assets) is not bool:
        raise ValueError('explicit asset collection flag required')
    with ExitStack() as files:
        return check_files(root, files, player_kind, artwork, native_executable=native_executable, collect_assets=collect_assets)


def check_files(root, files, player_kind, artwork=None, *, native_executable=None, collect_assets=False):
    if player_kind not in ('player', 'player-held'):
        raise ValueError('known player reference required')
    raw = owned_file(files, root / 'sampling.json').read(16385)
    if len(raw) > 16384:
        raise ValueError('bounded sampling manifest required')
    manifest = json.loads(raw)
    if (manifest.get('kind') != 'ambient-room-monitor-sampling-experiment'
            or manifest.get('complete') is not True or manifest.get('synthetic_fixture') is not True
            or (manifest.get('width'), manifest.get('height'), manifest.get('face')) != (1024, 1024, 1)):
        raise ValueError('exact complete cube diagnostic required')
    handle = owned_file(files, root / 'room3d.bundle.js')
    if hashlib.file_digest(handle, 'sha256').hexdigest() != manifest['scene_sha256']:
        raise ValueError('saved source digest mismatch')
    frames = {}
    for kind in ('black', 'white', 'uv', 'lod', player_kind):
        records = [row for row in manifest['records'] if row['kind'] == kind]
        if len(records) != 1 or records[0]['file'] != kind + '.rgba16':
            raise ValueError('exact diagnostic files required')
        path = root / records[0]['file']
        handle = owned_file(files, path, 1024 * 1024 * 4 * 2)
        if hashlib.file_digest(handle, 'sha256').hexdigest() != records[0]['sha256']:
            raise ValueError('cube reference digest mismatch')
        frames[kind] = np.memmap(handle, dtype='<f2', mode='r', shape=(1024, 1024, 4))
    mask = np.any(frames['black'] != frames['white'], axis=2)
    yy, xx = np.where(mask)
    uv = frames['uv'][mask].astype(np.float32)
    u, v = uv[:, 0] + uv[:, 2] / 1024, uv[:, 1] + uv[:, 3] / 1024
    ld = frames['lod'][mask].astype(np.float32)
    lod = ld[:, 0] + ld[:, 1] + ld[:, 2] / 1024
    if (not len(xx) or not np.isfinite(uv).all() or not np.isfinite(lod).all()
            or np.any(u < 0) or np.any(u > 1) or np.any(v < 0) or np.any(v > 1)
            or np.any(lod < 2) or np.any(lod >= 3)):
        raise ValueError('experiment only supports observed in-range UV and mip2/3')
    base = frames['black'][mask, :3].astype(np.float32)
    coefficient = frames['white'][mask, :3].astype(np.float32) - base
    actual = frames[player_kind][mask, :3].astype(np.float32)
    texture_path = root / (player_kind + '-texture.png')
    texture_file = owned_file(files, texture_path)
    texture_sha = hashlib.file_digest(texture_file, 'sha256').hexdigest()
    player_record = next(row for row in manifest['records'] if row['kind'] == player_kind)
    texture_binding = player_record.get('texture_sha256')
    if texture_binding is not None and texture_binding != texture_sha:
        raise ValueError('captured texture digest mismatch')
    texture_file.seek(0)
    with Image.open(texture_file) as image:
        if image.size != (640, 360):
            raise ValueError('exact original texture dimensions required')
        texture_bytes = np.asarray(image.convert('RGB')).copy()
    origin = manifest.get('artwork_origin', 'browser-canvas-export')
    original_bytes_verified = verify_original_pixels(files, root, manifest, player_record, player_kind, texture_bytes)
    prepared_difference = None
    if artwork is not None:
        colour = next(row['value'] for row in manifest['values'] if row['channel'] == 'cheerlights.color')
        pixels = artwork.texture(manifest['playback' if player_kind == 'player' else 'held_playback'],
                                 cheerlights_color=colour if colour.startswith('#') else None)
        if pixels is None:
            raise ValueError('prepared image missing for actual reference playback')
        difference = np.abs(pixels.astype(np.int16) - texture_bytes.astype(np.int16))
        prepared_difference = {'max_error': int(difference.max()), 'changed_channels': int(np.count_nonzero(difference)),
                               'rgb_sha256': hashlib.sha256(pixels.tobytes()).hexdigest()}
        texture_bytes = pixels
    texture = texture_bytes.astype(np.float32) / 255
    projector = None
    reference_projection_error = None
    backend_sha = hashlib.sha256(json.dumps(manifest['graphics'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if 'projection' in manifest:
        plan = manifest['projection']
        if (plan.get('file'), plan.get('x'), plan.get('y'), plan.get('width'), plan.get('height'), plan.get('face')) != ('projection.weights32', 468, 530, 74, 48, 1):
            raise ValueError('exact measured projection region required')
        handle = owned_file(files, root / 'projection.weights32', 74 * 48 * 4 * 4)
        raw = handle.read()
        if hashlib.sha256(raw).hexdigest() != plan['sha256']:
            raise ValueError('measured projection digest mismatch')
        weights = np.frombuffer(raw, dtype='<f4').reshape(48, 74, 4)
        projector = files.enter_context(MonitorProjector(weights, scene_sha256=manifest['scene_sha256'],
            backend_sha256=backend_sha, allow_fixture=True,
            backend='python' if native_executable is None else 'rust', native_executable=native_executable))
        if player_record.get('spherical_file') != player_kind + '-spherical.rgba16':
            raise ValueError('matching independent spherical reference required')
        handle = owned_file(files, root / player_record['spherical_file'], 1920 * 1080 * 4 * 2)
        if hashlib.file_digest(handle, 'sha256').hexdigest() != player_record['spherical_sha256']:
            raise ValueError('spherical reference digest mismatch')
        spherical_pixels = np.memmap(handle, dtype='<f2', mode='r', shape=(1080, 1920, 4))
        reference = spherical_pixels[530:578, 468:542, :3].astype(np.float32)
        exact = projector.project(frames[player_kind][:, :, :3].astype(np.float32), scene_sha256=manifest['scene_sha256'], backend_sha256=backend_sha)
        difference = np.abs(display_rgb(exact).astype(np.int16) - display_rgb(reference).astype(np.int16))
        reference_projection_error = {'max_display_error': int(difference.max()), 'mean_display_error': float(difference.mean())}
    transfer = None
    if 'transfer' in manifest:
        if manifest['transfer']['file'] != 'transfer.json':
            raise ValueError('fixed transfer file required')
        transfer_raw = owned_file(files, root / 'transfer.json').read(16385)
        if len(transfer_raw) > 16384 or hashlib.sha256(transfer_raw).hexdigest() != manifest['transfer']['sha256']:
            raise ValueError('bounded exact transfer probe required')
        transfer_data = json.loads(transfer_raw)
        if (transfer_data.get('schema') != 1 or transfer_data.get('kind') != 'monitor-srgb-transfer'
                or type(transfer_data.get('values')) is not list or len(transfer_data['values']) != 256
                or any(type(value) not in (int, float) for value in transfer_data['values'])):
            raise ValueError('exact numeric transfer strip required')
        transfer = np.asarray(transfer_data['values'], dtype=np.float64)
        if (not np.isfinite(transfer).all() or transfer[0] != 0 or transfer[-1] != 1
                or not np.all(np.diff(transfer) > 0)):
            raise ValueError('monotonic bounded transfer strip required')
    native = None
    canonical = manifest.get('mip_mode') == 'canonical'
    if canonical and not original_bytes_verified:
        raise ValueError('canonical reference needs original prepared source pixels')
    sampler_method = 'canonical-standard-byte' if canonical else 'measured-standard-byte'
    native_matches = None
    native_screen = None
    screen_matches = None
    whole_frame = None
    if transfer is not None:
        context_sha = monitor_context_digest(manifest['values'], manifest['seconds'])
        bindings = dict(scene_sha256=manifest['scene_sha256'], backend_sha256=backend_sha, context_sha256=context_sha)
        sampler_class = CanonicalMonitorTextureSampler if canonical else MonitorTextureSampler
        sampler = files.enter_context(sampler_class(u, v, lod, base, coefficient, transfer,
            **bindings, allow_fixture=True, backend='python' if native_executable is None else 'rust',
            native_executable=native_executable))
        native = sampler.render(texture_bytes, **bindings)
        if projector is not None:
            screen = MonitorScreenRenderer(sampler, projector, frames['black'][:, :, :3],
                xx.astype(np.int32), yy.astype(np.int32), **bindings, allow_fixture=True)
            native_screen = screen.render(texture_bytes, **bindings)
            if artwork is not None:
                # Reference-backed whole-frame fixture, NOT the production
                # motion renderer or a synchronized writer/encoder test.
                base_image = display_rgb(spherical_pixels[:, :, :3].astype(np.float32))
                now = 1796958000000
                snapshot = {'schema': 1, 'records': [{**row, 'observed_at': '2026-12-11T03:00:00.000Z',
                    'expires_at': now + 90000} for row in manifest['values']]}
                renderer = files.enter_context(PlayerRoomRenderer(lambda *args: base_image, screen, artwork,
                    scene_sha256=manifest['scene_sha256'], backend_sha256=backend_sha, allow_fixture=True,
                    backend='python' if native_executable is None else 'rust', native_executable=native_executable))
                output = renderer(snapshot, now, manifest['seconds'], manifest['playback' if player_kind == 'player' else 'held_playback'])
                outside = output.copy();outside[530:578, 468:542] = base_image[530:578, 468:542]
                if not np.array_equal(outside, base_image) or not np.array_equal(output[530:578, 468:542], display_rgb(native_screen)):
                    raise ValueError('whole-frame handoff changed outside the screen or lost prepared pixels')
                whole_frame = {'reference_backed_fixture': True, 'outside_unchanged': True,
                               'screen_matches': True, 'read_only': not output.flags.writeable,
                               'production_room_renderer': False, 'writer_qualified': False}
    methods = ['linear-float', 'linear-encoded-byte', 'encoded-byte']
    if transfer is not None:
        methods += ['measured-linear-float', 'measured-standard-byte', 'measured-inverse-byte']
        if canonical:
            methods.append('canonical-standard-byte')
    results = []
    for method in methods:
        measured = method.startswith('measured-')
        decode = (lambda value: transfer[np.rint(value * 255).astype(np.int64)]) if measured else linear
        if method == 'canonical-standard-byte':
            rgba = np.full((360, 640, 4), 255, np.uint8)
            rgba[:, :, :3] = texture_bytes
            mips = [transfer[level[:, :, :3]] for level in monitor_mip_bytes(rgba)[:4]]
        else:
            mips = [texture if method == 'encoded-byte' else decode(texture)]
        for _ in range(0 if method == 'canonical-standard-byte' else 3):
            previous = mips[-1]
            h, w, _ = previous.shape
            result = previous[:h // 2 * 2, :w // 2 * 2].reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
            if method == 'encoded-byte':
                result = np.rint(result * 255) / 255
            elif method == 'linear-encoded-byte':
                result = linear(np.rint(encoded(result) * 255) / 255)
            elif method == 'measured-standard-byte':
                result = decode(np.rint(encoded(result) * 255) / 255)
            elif method == 'measured-inverse-byte':
                result = decode(np.rint(np.interp(result, transfer, np.arange(256))) / 255)
            mips.append(result)
        if method == 'encoded-byte':
            mips = [linear(image) for image in mips]
        for flip in (True,):
            vv, weight = (1 - v if flip else v), (lod - 2)[:, None]
            filtered = sample(mips[2], u, vv) * (1 - weight) + sample(mips[3], u, vv) * weight
            predicted = (base + coefficient * filtered).astype(np.float32)
            if method == sampler_method:
                native_matches = np.array_equal(native, predicted)
                if not native_matches:
                    raise ValueError('reusable native sampler differs from independent diagnostic')
            metrics = {'method': method, 'flip': flip,
                'negative_samples': int(np.count_nonzero(predicted < 0)),
                'linear_max_error': float(np.max(np.abs(predicted - actual)))}
            if np.isfinite(predicted).all() and np.all(predicted >= 0):
                error = np.abs(display_rgb(predicted).astype(np.int16) - display_rgb(actual).astype(np.int16))
                metrics.update(max_display_error=int(error.max()), mean_display_error=float(error.mean()),
                               changed_display_channels=int(np.count_nonzero(error)))
                if projector is not None:
                    cube = frames['black'][:, :, :3].astype(np.float32)
                    cube[mask] = predicted.astype(np.float16).astype(np.float32)
                    projected = projector.project(cube, scene_sha256=manifest['scene_sha256'], backend_sha256=backend_sha)
                    if method == sampler_method:
                        screen_matches = np.array_equal(native_screen, projected)
                        if not screen_matches:
                            raise ValueError('bounded native screen differs from full-cube reconstruction')
                    error = np.abs(display_rgb(projected).astype(np.int16) - display_rgb(reference).astype(np.int16))
                    metrics['spherical'] = {'max_display_error': int(error.max()), 'mean_display_error': float(error.mean()),
                                            'changed_display_channels': int(np.count_nonzero(error))}
            results.append(metrics)
    result = {'scene_sha256': manifest['scene_sha256'], 'texture_sha256': texture_sha,
        'sampler_method': sampler_method,
        'artwork_origin': origin, 'original_bytes_verified': original_bytes_verified,
        'player_kind': player_kind, 'measured_transfer': transfer is not None,
        'reference_projection_error': reference_projection_error,
        'texture_binding_verified': texture_binding is not None,
        'prepared_artwork': prepared_difference,
        'whole_frame': whole_frame,
        'reusable_sampler_matches': native_matches,
        'bounded_screen_matches': screen_matches,
        'cube_footprint': list(projector.sampling_region) if projector is not None else None,
        'sampled_pixels': len(xx), 'bounds': list(map(int, (xx.min(), yy.min(), xx.max() + 1, yy.max() + 1))),
        'lod_range': [float(lod.min()), float(lod.max())], 'results': results,
        'native_sampler_qualified': False, 'live_acceptance': False}
    if collect_assets:
        selected = next(row for row in results if row['method'] == sampler_method)
        if (not canonical or not original_bytes_verified or native_executable is None
                or native_matches is not True or screen_matches is not True or projector is None
                or selected.get('spherical', {}).get('max_display_error', 256) > 1):
            raise ValueError('passing native canonical reference required before packing arrays')
        specs = {'u': (u, '<f4'), 'v': (v, '<f4'), 'lod': (lod, '<f4'),
                 'base': (base, '<f4'), 'coefficient': (coefficient, '<f4'),
                 'transfer': (transfer, '<f8'), 'x': (xx, '<i4'), 'y': (yy, '<i4'),
                 'black_cube': (frames['black'][:, :, :3], '<f2'), 'projection': (weights, '<f4')}
        result['_assets'] = {name: np.asarray(value, dtype=dtype).tobytes() for name, (value, dtype) in specs.items()}
    return result


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        raise ValueError('Provide exact private sampling directory and optional player/player-held')
    print(json.dumps(check(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) == 3 else 'player'), sort_keys=True))
