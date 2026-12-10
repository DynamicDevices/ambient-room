#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Pack one original synthetic full-scene frame, never a household photograph."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zlib

import numpy as np

root = Path(sys.argv[1]).resolve(strict=True)
manifest = json.loads((root / 'capture.json').read_text())
if (manifest.get('schema'), manifest.get('synthetic_fixture'), manifest.get('width'), manifest.get('height')) != (1, True, 1920, 1080):
    raise ValueError('known synthetic production capture required')
raw = sys.stdin.buffer.read(1920 * 1080 * 4 * 2 + 1)
if len(raw) != 1920 * 1080 * 4 * 2:
    raise ValueError('exact full-scene RGBA16 input required')
rgba = np.frombuffer(raw, dtype='<f2').reshape(1080, 1920, 4)
if not np.isfinite(rgba).all() or (rgba[:, :, :3] < 0).any() or not (rgba[:, :, 3] == 1).all():
    raise ValueError('finite opaque nonnegative full-scene capture required')
rgb = rgba[:, :, :3].astype('<f4')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(name, data):
    path = root / name
    # Exact generated files only. Reconcile a completed write whose parent
    # checkpoint was interrupted; never replace different pre-existing data.
    if path.exists():
        if path.is_symlink() or path.read_bytes() != data:
            raise ValueError('existing asset differs; refusing overwrite')
    else:
        with path.open('xb') as stream:
            stream.write(data)
    return {'file': name, 'sha256': sha(data)}


if sys.argv[2] == 'background':
    buffer = io.BytesIO()
    np.save(buffer, rgb, allow_pickle=False)
    result = save('background.npy', buffer.getvalue())
    result['context_sha256'] = sha(rgb.tobytes())
    print(json.dumps(result, separators=(',', ':')))
else:
    index = int(sys.argv[2])
    if str(index) != sys.argv[2] or not 0 <= index < manifest['frames']:
        raise ValueError('declared integer frame index required')
    record = manifest['background']
    background_bytes = (root / 'background.npy').read_bytes()
    if sha(background_bytes) != record['sha256']:
        raise ValueError('background bytes changed')
    background = np.load(io.BytesIO(background_bytes), allow_pickle=False)
    if background.dtype != np.dtype('<f4') or background.shape != rgb.shape or sha(background.tobytes()) != record['context_sha256']:
        raise ValueError('wrong background context')
    changed = np.any(rgb != background, axis=2)
    tiles, pieces = [], []
    for y in range(0, 1080, 64):
        for x in range(0, 1920, 64):
            h, w = min(64, 1080 - y), min(64, 1920 - x)
            if not changed[y:y+h, x:x+w].any():
                continue
            tiles.append([x, y, w, h])
            pieces.append((rgb[y:y+h, x:x+w] - background[y:y+h, x:x+w]).tobytes())
    payload = b''.join(pieces)
    compressed = zlib.compress(payload, 3)
    if zlib.decompress(compressed) != payload:
        raise ValueError('compression roundtrip failed')
    # Prove this exact complete source frame, not merely selected opaque pixels.
    reconstructed = background.copy()
    offset = 0
    for x, y, w, h in tiles:
        count = w * h * 3 * 4
        patch = np.frombuffer(payload, dtype='<f4', offset=offset, count=w*h*3).reshape(h, w, 3)
        reconstructed[y:y+h, x:x+w] += patch
        offset += count
    if not np.array_equal(reconstructed, rgb):
        raise ValueError('sparse frame does not exactly reconstruct its full reference')
    payload_record = {**save(f'frame-{index}.zlib', compressed), 'raw_bytes': len(payload)}
    data = json.dumps({'schema': 1, 'index': index, 'tiles': tiles, 'payload': payload_record}, separators=(',', ':')).encode()
    result = {**save(f'frame-{index}.json', data), 'index': index,
              'compressed_bytes': len(compressed), 'raw_bytes': len(payload), 'tiles': len(tiles),
              'reference_sha256': sha(rgb.tobytes()), 'linear_max_error': 0}
    print(json.dumps(result, separators=(',', ':')))
