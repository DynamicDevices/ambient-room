#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite local joint-cohort reconstruction and real H.264 encode proof.

Diagnostic fixtures only: not a live asset loader or complete state catalogue.
Run once with the exact directory printed by pack-room-motion-proof.py.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / 'guest'))
from room_compositor import display_rgb
from room_assets import load_cohort, state_key
from room_state import milliseconds


def load_array(directory, record, shape):
    name = record['file']
    if not isinstance(name, str) or Path(name).name != name:
        raise ValueError('local flat asset filename required')
    path = directory / name
    if path.is_symlink() or path.resolve().parent != directory.resolve():
        raise ValueError('asset escaped cohort directory')
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != record['sha256']:
        raise ValueError('asset digest mismatch')
    # Verify the same bytes we decode, not a second potentially changed read.
    import io
    value = np.load(io.BytesIO(payload), allow_pickle=False)
    if value.dtype != np.dtype('<f4') or value.shape != shape or not np.isfinite(value).all():
        raise ValueError('wrong finite float32 asset shape/type')
    # Bytes-backed arrays cannot be made writable by a downstream caller.
    return np.frombuffer(value.tobytes(), dtype='<f4').reshape(shape)


def check_case(root, case):
    directory = root / case
    manifest = json.loads((directory / 'manifest.json').read_text())
    if (manifest.get('schema'), manifest.get('kind'), manifest.get('synthetic_fixture'),
            manifest.get('cohort'), manifest.get('width'), manifest.get('height')) != (
            1, 'ambient-room-radiance-cohort', True, case, 1920, 1080):
        raise ValueError('known synthetic1080p cohort required')
    phases = manifest['phases']
    fps = manifest['fps']
    if len(phases) != 4 or phases != [0, .5, 1, 1.5] or fps != 2:
        raise ValueError('expected four2Hz diagnostic samples')
    snapshot = manifest['case']['active']
    context = state_key(snapshot, max(milliseconds(row['observed_at']) for row in snapshot['records']))
    scene_path = Path(__file__).resolve().parents[1] / 'public/room3d.bundle.js'
    scene = hashlib.sha256(scene_path.read_bytes()).hexdigest()
    arguments = dict(expected_state=context, expected_scene=scene, max_asset_bytes=512 * 1024 * 1024)
    try:
        load_cohort(directory / 'cohort.json', **arguments)
    except ValueError:
        pass
    else:
        raise ValueError('live loader unexpectedly admitted a fixture')
    cohort = load_cohort(directory / 'cohort.json', **arguments, allow_fixture=True)
    if cohort.fps != fps or cohort.frames != len(phases):
        raise ValueError('diagnostic envelope differs from loaded cohort')
    background, patches = cohort.background, cohort.patches
    # Offline qualification compares scene-linear reference buffers explicitly.
    compositor = cohort.compositor(backend='python')
    max_linear_error = max_display_error = 0
    for index, phase in enumerate(phases):
        actual = compositor.render(patches, phase)
        source = root.parent / f'motion-{case}-{index}.rgba16'
        if source.stat().st_size != 1080 * 1920 * 4 * 2:
            raise ValueError('wrong full reference size')
        reference = np.memmap(source, dtype='<f2', mode='r', shape=(1080, 1920, 4))
        reference_rgb = reference[:, :, :3].astype(np.float32)
        max_linear_error = max(max_linear_error, float(np.max(np.abs(compositor.working - reference_rgb))))
        expected = display_rgb(reference_rgb, manifest['exposure'])
        max_display_error = max(max_display_error, int(np.max(np.abs(actual.astype(np.int16) - expected))))
    if max_linear_error != 0 or max_display_error != 0:
        raise ValueError(f'joint reconstruction failed: {max_linear_error}, {max_display_error}')
    # Returning to the base must remove every animated shadow/object difference.
    if not np.array_equal(compositor.render([], 0), display_rgb(background, manifest['exposure'])):
        raise ValueError('dirty region cleanup failed')
    output = Path(tempfile.mkdtemp(prefix=f'encode-{case}-', dir=root)) / 'proof.mp4'
    command = ['/usr/bin/ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error',
               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-video_size', '1920x1080',
               '-framerate', '20', '-i', 'pipe:0', '-an', '-c:v', 'libx264',
               '-preset', 'ultrafast', '-tune', 'zerolatency', '-threads', '1',
               '-pix_fmt', 'yuv420p', '-b:v', '4500k', '-maxrate', '6000k',
               '-bufsize', '6000k', '-g', '40', str(output)]
    before_self = resource.getrusage(resource.RUSAGE_SELF)
    before_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for index in range(120):
            encoder.stdin.write(compositor.render(patches, index / 20).tobytes())
        encoder.stdin.close()
        encoder.wait(timeout=30)
        error = encoder.stderr.read(4096)
        if encoder.returncode:
            raise RuntimeError(f'local encoder failed: {error.decode(errors="replace")}')
    finally:
        if encoder.poll() is None:
            encoder.kill()
            encoder.wait()
        encoder.stderr.close()
    elapsed = time.monotonic() - start
    after_self = resource.getrusage(resource.RUSAGE_SELF)
    after_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = sum((after_self.ru_utime - before_self.ru_utime, after_self.ru_stime - before_self.ru_stime,
               after_child.ru_utime - before_child.ru_utime, after_child.ru_stime - before_child.ru_stime))
    probe = json.loads(subprocess.check_output([
        '/usr/bin/ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames',
        '-show_entries', 'stream=codec_name,width,height,avg_frame_rate,nb_read_frames',
        '-of', 'json', str(output)], timeout=30))['streams'][0]
    if probe != {'codec_name': 'h264', 'width': 1920, 'height': 1080,
                 'avg_frame_rate': '20/1', 'nb_read_frames': '120'}:
        raise ValueError(f'encoded frame validation failed: {probe}')
    return {'case': case, 'tiles': len(patches), 'linear_max_error': max_linear_error,
            'display_max_error': max_display_error, 'frames': 120, 'video_seconds': 6,
            'exact_state_loader': True, 'fixture_rejected_by_default': True,
            'loaded_asset_bytes': cohort.asset_bytes,
            'wall_seconds': round(elapsed, 4), 'unpaced_fps': round(120 / elapsed, 2),
            'combined_cpu_seconds_per_video_second': round(cpu / 6, 4),
            'python_process_peak_rss_kib': after_self.ru_maxrss,
            'child_process_peak_rss_kib': after_child.ru_maxrss,
            'output_bytes': output.stat().st_size, 'encoded': probe, 'output': str(output)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('atlas', type=Path)
    args = parser.parse_args()
    result = {'synthetic_fixture': True, 'host': 'local-workstation', 'sample_hz': 2,
              'output_fps': 20, 'paced': False, 'audio': False,
              'live_acceptance': False, 'cases': [check_case(args.atlas.resolve(), name)
                                                  for name in ('pets', 'race')]}
    receipt = args.atlas / 'local-encode-proof.json'
    receipt.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, separators=(',', ':')))
