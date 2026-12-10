#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""One bounded decoded-frame comparison of a failed finite lighting clip."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _json, _read, _sha
from room_compositor import display_rgb


def main(capture, clip):
    manifest = _json(_read(capture/'capture.json', 1024*1024))
    ids = ['held-0', 'held-1', 'held-4', 'held-5', 'held-6', 'held-7', 'held-unknown-0', 'held-unknown-3']
    references = []
    for name in ids:
        index = next(index for index, row in enumerate(manifest['rows']) if row['id'] == name)
        record = manifest['completed'][index]
        if record['index'] != index or record['file'] != f'frame-{index}.rgba16':
            raise ValueError('exact original reference required')
        data = _read(capture/record['file'], 1920*1080*8)
        if _sha(data) != record['sha256']:
            raise ValueError('reference changed')
        rgba = np.frombuffer(data, dtype='<f2').reshape(1080, 1920, 4)
        output = np.empty((1080, 1920, 3), dtype=np.uint8)
        for y in range(0, 1080, 32):
            output[y:y+32] = display_rgb(rgba[y:y+32, :, :3].astype(np.float32), manifest['exposure'])
        references.append(output)
    # Last frame of each2s observation interval; compare actual decoded pixels,
    # not a requested-state label or a process-is-running assertion.
    indices = [39+40*index for index in range(8)]
    expression = '+'.join(f'eq(n\\,{index})' for index in indices)
    decoded = subprocess.check_output(['/usr/bin/ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', str(clip),
        '-map', '0:v:0', '-vf', 'select='+expression, '-fps_mode', 'passthrough',
        '-pix_fmt', 'rgb24', '-threads', '1', '-f', 'rawvideo', 'pipe:1'], timeout=30)
    if len(decoded) != 8*1920*1080*3:
        raise ValueError('expected8decoded observation samples')
    frames = np.frombuffer(decoded, dtype=np.uint8).reshape(8, 1080, 1920, 3)
    comparisons = []
    for index, frame in zip(indices, frames):
        errors = [float(np.mean(np.abs(frame.astype(np.int16)-reference.astype(np.int16)))) for reference in references]
        order = sorted(range(8), key=errors.__getitem__)
        comparisons.append(dict(frame=index, closest=ids[order[0]], mean_abs_error=errors[order[0]],
                                next_closest=ids[order[1]], next_error=errors[order[1]]))
    result = dict(synthetic_fixture=True, decoded_comparisons=comparisons, live_acceptance=False)
    path = clip.parent/'decoded-diagnosis.json'
    if path.exists():
        raise ValueError('diagnosis already exists; preserve/reuse it')
    with path.open('x') as stream:
        json.dump(result, stream, indent=2)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('clip', type=Path)
    args = parser.parse_args()
    print(json.dumps(main(args.capture, args.clip), separators=(',', ':')))
