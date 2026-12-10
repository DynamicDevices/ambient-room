#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Losslessly split a frozen-pose fixture into selectively decoded planes."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import signal
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _json, _read, _sha
from room_light_response import FrozenLightResponse
from room_lz4 import compress_block, decompress_block


def main(path):
    payload = _read(path, 1024*1024)
    manifest = _json(payload)
    if manifest.get('synthetic_fixture') is not True:
        raise ValueError('original frozen-pose fixture required')
    scene = Path(__file__).resolve().parents[1]/'public/room3d.bundle.js'
    if _sha(scene.read_bytes()) != manifest['scene_sha256']:
        raise ValueError('source no longer matches current served scene')
    response = FrozenLightResponse(path, expected_geometry=manifest['geometry_sha256'], expected_scene=manifest['scene_sha256'],
        expected_seconds=manifest['seconds'], max_asset_bytes=128*1024*1024, allow_fixture=True)
    destination = Path(tempfile.mkdtemp(prefix='incremental-', dir=path.parent))
    result = {key: manifest[key] for key in ('synthetic_fixture', 'geometry_sha256', 'scene_sha256', 'seconds', 'width', 'height', 'exposure')}
    result.update(schema=5, kind='ambient-room-frozen-pose-incremental-light-response', codec='lz4-block',
                  parent_response_sha256=_sha(payload), planes=[dict(index=index, file=f'plane-{index}.lz4', bytes=0, blocks=[]) for index in range(28)])
    with ExitStack() as stack:
        streams = [stack.enter_context((destination/row['file']).open('xb')) for row in result['planes']]
        for strip in response.strips:
            coefficients = response._decode(strip)
            for index, (plane, stream) in enumerate(zip(result['planes'], streams)):
                raw = coefficients[index].tobytes()
                compressed = compress_block(raw)
                if decompress_block(compressed, len(raw)) != raw:
                    raise ValueError('selective coefficient roundtrip differs')
                stream.write(compressed)
                plane['blocks'].append(dict(offset=plane['bytes'], compressed_bytes=len(compressed), raw_bytes=len(raw),
                                            sha256=_sha(compressed), y=strip['y'], height=strip['height']))
                plane['bytes'] += len(compressed)
            del coefficients
    output = (json.dumps(result, indent=2)+'\n').encode()
    with (destination/'response.json').open('xb') as stream:
        stream.write(output)
    return dict(synthetic_fixture=True, frozen_pose=True, directory=str(destination),
                compressed_bytes=sum(row['bytes'] for row in result['planes']), manifest_sha256=_sha(output))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('response', type=Path)
    args = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite response split exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(args.response), separators=(',', ':')))
    finally:
        signal.alarm(0)
