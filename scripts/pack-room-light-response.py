#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Compile an existing verified joint-light diagnostic to bounded strips.

Frozen-pose synthetic fixtures only. Does not qualify moving-state rendering.
"""
import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import signal
import sys
import tempfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _sha
from room_light_response import compile_response, response_key
from room_lz4 import compress_block, decompress_block

_path = Path(__file__).with_name('check-room-light-interactions.py')
_spec = importlib.util.spec_from_file_location('light_diagnostic', _path)
diagnostic = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(diagnostic)


def main(directory, codec='zlib', *, scene_bundle=None):
    if codec not in ('zlib', 'lz4-block'):
        raise ValueError('known response codec required')
    manifest, files = diagnostic.read_capture(directory, scene_bundle=scene_bundle)
    directory = directory.resolve(strict=True)
    now = 1796896800000
    stamp = datetime.fromtimestamp(now/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    snapshot = {'schema': 1, 'records': [{**row, 'observed_at': stamp, 'expires_at': now+90000} for row in manifest['active']]}
    result = {'schema': 4, 'kind': 'ambient-room-frozen-pose-light-response', 'synthetic_fixture': True,
              'scene_sha256': manifest['scene_sha256'], 'geometry_sha256': response_key(snapshot, now),
              **{key: manifest[key] for key in ('seconds', 'width', 'height', 'exposure')}, 'codec': codec, 'strips': []}
    destination = Path(tempfile.mkdtemp(prefix='light-response-', dir=directory))
    compressed_total = 0
    for strip, y in enumerate(range(0, 1080, 32)):
        samples = diagnostic.capture_strip(manifest, files, strip, y, basis_only=True)
        coefficients = compile_response(samples)
        raw = coefficients.tobytes()
        compressed = compress_block(raw) if codec == 'lz4-block' else zlib.compress(raw, 3)
        restored = decompress_block(compressed, len(raw)) if codec == 'lz4-block' else zlib.decompress(compressed)
        if restored != raw:
            raise ValueError('compiled coefficients changed during compression')
        name = f'strip-{strip}.{"lz4" if codec == "lz4-block" else "zlib"}'
        with (destination/name).open('xb') as stream:
            stream.write(compressed)
        result['strips'].append({'file': name, 'sha256': _sha(compressed), 'y': y,
                                  'height': coefficients.shape[1], 'raw_bytes': len(raw),
                                  'compressed_bytes': len(compressed)})
        compressed_total += len(compressed)
        del samples, coefficients, raw, compressed, restored
    payload = (json.dumps(result, indent=2)+'\n').encode()
    with (destination/'response.json').open('xb') as stream:
        stream.write(payload)
    return {'synthetic_fixture': True, 'frozen_pose': True, 'directory': str(destination),
            'manifest_sha256': _sha(payload), 'codec': codec, 'strips': len(result['strips']),
            'compressed_bytes': compressed_total, 'geometry_sha256': result['geometry_sha256'],
            'scene_sha256': result['scene_sha256'], 'seconds': result['seconds']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--codec', choices=('zlib', 'lz4-block'), default='zlib')
    parser.add_argument('--scene-bundle', type=Path, help='Exact saved candidate; defaults to the frozen served bundle')
    arguments = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite response packing exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(arguments.capture, arguments.codec, scene_bundle=arguments.scene_bundle), separators=(',', ':')))
    finally:
        signal.alarm(0)
