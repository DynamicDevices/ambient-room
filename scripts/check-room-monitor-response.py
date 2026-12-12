#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Measure held-out solid-colour response, not arbitrary texture acceptance."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

import numpy as np
sys.path.insert(0, str(Path(__file__).parent / 'guest'))
from room_compositor import display_rgb


def owned_file(stack, path, size=None):
    handle = stack.enter_context(os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb'))
    details = os.fstat(handle.fileno())
    if not stat.S_ISREG(details.st_mode) or size is not None and details.st_size != size:
        raise ValueError('regular exact-size reference required')
    return handle


def check(root):
    with ExitStack() as stack:
        handle = owned_file(stack, root / 'response.json')
        raw = handle.read(16385)
        if len(raw) > 16384:
            raise ValueError('bounded response manifest required')
        manifest = json.loads(raw)
        if (manifest.get('kind') != 'ambient-room-monitor-response-experiment'
                or manifest.get('complete') is not True or manifest.get('synthetic_fixture') is not True
                or (manifest.get('width'), manifest.get('height')) != (1920, 1080)):
            raise ValueError('complete exact reference experiment required')
        bundle = owned_file(stack, root / 'room3d.bundle.js')
        if hashlib.file_digest(bundle, 'sha256').hexdigest() != manifest['scene_sha256']:
            raise ValueError('saved scene digest mismatch')
        results = []
        for mask in (0, 15):
            with ExitStack() as files:
                frames = {}
                for probe in ('black', 'white', 'red', 'green', 'blue', 'gray'):
                    matches = [row for row in manifest['records'] if row['mask'] == mask and row['probe'] == probe]
                    if len(matches) != 1 or matches[0]['file'] != f'{mask}-{probe}.rgba16':
                        raise ValueError('exact response reference required')
                    handle = owned_file(files, root / matches[0]['file'], 1920 * 1080 * 4 * 2)
                    if hashlib.file_digest(handle, 'sha256').hexdigest() != matches[0]['sha256']:
                        raise ValueError('response reference digest mismatch')
                    frames[probe] = np.memmap(handle, dtype='<f2', mode='r', shape=(1080, 1920, 4))
                yy, xx = np.where(np.any(frames['white'] != frames['black'], axis=2))
                if not len(xx):
                    raise ValueError('no monitor response')
                x, y, right, bottom = map(int, (xx.min(), yy.min(), xx.max() + 1, yy.max() + 1))
                pixels = {key: value[y:bottom, x:right, :3].astype(np.float32) for key, value in frames.items()}
                if any(not np.isfinite(value).all() for value in pixels.values()):
                    raise ValueError('nonfinite monitor samples')
                base = pixels['black']
                white = base + sum(pixels[colour] - base for colour in ('red', 'green', 'blue'))
                encoded_gray = 128 / 255
                linear_gray = ((encoded_gray + .055) / 1.055) ** 2.4
                gray = base + (white - base) * linear_gray
                metrics = {}
                for key, predicted in (('white', white), ('gray', gray)):
                    metrics[key] = {'max_linear_error': float(np.max(np.abs(predicted - pixels[key]))),
                        'negative_samples': int(np.count_nonzero(predicted < 0))}
                    if np.all(predicted >= 0):
                        error = np.abs(display_rgb(predicted).astype(np.int16) - display_rgb(pixels[key]).astype(np.int16))
                        metrics[key].update(max_display_error=int(error.max()), changed_display_channels=int(np.count_nonzero(error)))
                results.append({'mask': mask, 'bounds': [x, y, right, bottom], 'held_out': metrics})
        return {'scene_sha256': manifest['scene_sha256'], 'results': results,
                'arbitrary_texture_qualified': False, 'live_acceptance': False}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise ValueError('Provide exact private monitor-response directory')
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True))
