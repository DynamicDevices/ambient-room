#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Independent synthetic mip calibration. Measurements are not qualification."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0, str(Path(__file__).parent / 'guest'))
from room_monitor_mips import monitor_mip_bytes


def pattern_image(pattern):
    y, x, c = np.ogrid[:360, :640, :3]
    if pattern == 'ramp':
        return ((x + y + c * 43) % 256).astype(np.uint8)
    if pattern == 'detail':
        return ((x * 73 + y * 151 + c * 47 + (x * y) % 251) % 256).astype(np.uint8)
    raise ValueError('known synthetic pattern required')


def mip(image, transfer, model):
    h, w, channels = image.shape
    average = image.reshape(h // 2, 2, w // 2, 2, channels).mean(axis=(1, 3))
    if model == 'linear-float':
        return average
    if model == 'standard-byte':
        encoded = np.where(average <= .0031308, average * 12.92,
                           1.055 * average ** (1 / 2.4) - .055) * 255
    elif model == 'inverse-byte':
        encoded = np.interp(average, transfer, np.arange(256))
    else:
        raise ValueError('known independent mip model required')
    return transfer[np.rint(encoded).astype(np.int64)]


def measure(predicted, actual):
    error = np.abs(predicted - actual)
    return {'max_linear_error': float(error.max()), 'mean_linear_error': float(error.mean())}


def check(root):
    manifest = json.loads((root / 'mips.json').read_text())
    if (manifest.get('schema') != 1 or manifest.get('kind') != 'ambient-room-monitor-mip-calibration'
            or manifest.get('complete') is not True or manifest.get('synthetic_fixture') is not True
            or len(manifest.get('records', [])) != 8):
        raise ValueError('complete eight-probe synthetic capture required')
    if hashlib.sha256((root / 'room3d.bundle.js').read_bytes()).hexdigest() != manifest['scene_sha256']:
        raise ValueError('capture source identity mismatch')
    def bound_bytes(record, expected):
        if record['file'] != expected:
            raise ValueError('exact local calibration filename required')
        raw = (root / expected).read_bytes()
        if hashlib.sha256(raw).hexdigest() != record['sha256']:
            raise ValueError('calibration digest mismatch')
        return raw
    transfer = np.asarray(json.loads(bound_bytes(manifest['transfer'], 'transfer.json'))['values'])
    if (transfer.shape != (256,) or not np.isfinite(transfer).all() or transfer[0] != 0
            or transfer[-1] != 1 or not np.all(np.diff(transfer) > 0)):
        raise ValueError('independent monotonic transfer strip required')
    results = []
    mode = manifest.get('mip_mode', 'gpu')
    if mode not in ('gpu', 'canonical'):
        raise ValueError('known mip generation mode required')
    for pattern in ('ramp', 'detail'):
        # readRenderTargetPixels starts at the lower left; canvas starts at top.
        initial = transfer[pattern_image(pattern)[::-1]]
        rgba = np.full((360, 640, 4), 255, np.uint8)
        rgba[:, :, :3] = pattern_image(pattern)
        canonical = monitor_mip_bytes(rgba)
        models = {name: initial for name in ('linear-float', 'standard-byte', 'inverse-byte')}
        previous = None
        for level in range(4):
            records = [row for row in manifest['records'] if row['pattern'] == pattern and row['level'] == level]
            if len(records) != 1:
                raise ValueError('unique pattern/level required')
            record = records[0]
            width, height = 640 // 2 ** level, 360 // 2 ** level
            if (record['width'], record['height']) != (width, height):
                raise ValueError('exact mip dimensions required')
            raw = bound_bytes(record, f'{pattern}-{level}.rgba32')
            if len(raw) != width * height * 16:
                raise ValueError('exact float calibration extent required')
            rgba = np.frombuffer(raw, '<f4').reshape(height, width, 4)
            if not np.isfinite(rgba).all() or np.any(rgba < 0) or np.any(rgba > 1) or not np.all(rgba[:, :, 3] == 1):
                raise ValueError('finite normalized opaque GPU calibration required')
            actual = rgba[:, :, :3]
            if level == 0:
                error = measure(initial, actual)
                if error['max_linear_error'] > .0002:
                    raise ValueError(f'upload/coordinate baseline mismatch: {error}')
                results.append({'pattern': pattern, 'level': level, 'upload': error})
            else:
                models = {name: mip(image, transfer, name) for name, image in models.items()}
                results.append({'pattern': pattern, 'level': level,
                    'canonical_byte_storage': measure(transfer[canonical[level][::-1, :, :3]], actual),
                    'recursive': {name: measure(image, actual) for name, image in models.items()},
                    'one_step_from_gpu': {name: measure(mip(previous, transfer, name), actual) for name in models}})
            previous = actual.astype(np.float64)
    readbacks = [row.get('canvas_readback') for row in manifest['records']]
    readback_exact = (None if any(row is None for row in readbacks) else
                      all(row.get('changedChannels') == 0 and row.get('maxByteError') == 0 for row in readbacks))
    return {'scene_sha256': manifest['scene_sha256'], 'mip_mode': mode, 'results': results,
            'canvas_readbacks': readbacks, 'canvas_readback_exact': readback_exact,
            'canonical_input_trusted': mode == 'canonical' and readback_exact is True,
            'native_sampler_qualified': False, 'live_acceptance': False}


if __name__ == '__main__':
    result = check(Path(sys.argv[1]))
    if len(sys.argv) == 3:
        with Path(sys.argv[2]).open('x') as output:
            json.dump(result, output, indent=2)
        print(json.dumps({'report': sys.argv[2], 'results': result['results']}))
    else:
        print(json.dumps(result, indent=2))
