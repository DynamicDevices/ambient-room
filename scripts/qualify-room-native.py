#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite OFFLINE comparison using the actual writer and original AAC.

Fixed saved lamp cohort only, not a general room renderer or live broadcast.
Run each backend in a separate, identically constrained container unit.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sys
import time

import av
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / 'guest'))
from room_compositor import LinearSparseCompositor, RadiancePatch
from room_native_compositor import NativeCompositor


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def cgroup():
    # cgroup namespace paths can differ inside LXC. Record only the path that
    # actually contains this process; never guess a limit from a unit name.
    relative = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines()
                    if line.startswith('0::'))
    root = Path('/sys/fs/cgroup') / relative.lstrip('/')
    result = {'path': relative}
    for name in ('cpu.max', 'memory.max', 'memory.peak', 'memory.events', 'cpu.stat',
                 'memory.swap.max', 'pids.max'):
        try:
            result[name] = (root / name).read_text().strip()
        except OSError:
            result[name] = None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=['python', 'rust'], required=True)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--media', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    scripts = Path(__file__).resolve().parent
    capture = module('native_capture', scripts / 'compare-room-native.py')
    writer_path = scripts / 'guest' / 'stream-twin.py'
    writer = module('native_writer', writer_path)
    base, changed, manifest = capture.load_capture(args.capture)
    token = hashlib.sha256(base.astype('<f4', copy=False).tobytes()).hexdigest()
    patch = RadiancePatch((changed - base)[None], 0, 0, token)
    del changed
    renderer = (LinearSparseCompositor(base, manifest['exposure']) if args.backend == 'python'
                else NativeCompositor(args.native, base, manifest['exposure']))
    del base

    class Frames:
        last = None
        image = None
        generations = []

        def frame(self, seconds):
            # Same event-driven static-generation cache for BOTH backends.
            state = int(round(seconds * 20)) // 20 % 2
            if state != self.last:
                self.image = renderer.render([patch] if state else [], seconds)
                self.last = state
                self.generations.append({'frame': int(round(seconds * 20)), 'lamp': state})
            return self.image, 'room'

    frames = Frames()
    started = time.monotonic()
    before = cgroup()
    try:
        stats = writer.encode_twin(args.media, None, args.output, time.time() + 30,
                                   None, frame_source=frames, width=1920, height=1080,
                                   seconds=4, paced=True, network=False)
    finally:
        if args.backend == 'rust':
            renderer.close()
    after = cgroup()
    # Prove complete video decoding and nonzero actual original audio decoding.
    with av.open(str(args.output)) as encoded:
        video_frames = sum(1 for _ in encoded.decode(video=0))
    with av.open(str(args.output)) as encoded:
        audio_frames = list(encoded.decode(audio=0))
        audio_nonzero = any(np.any(frame.to_ndarray()) for frame in audio_frames)
    report = dict(kind='fixed-cohort-offline-writer-only', backend=args.backend,
                  source=manifest['scene_sha256'], writer_sha256=hashlib.sha256(writer_path.read_bytes()).hexdigest(),
                  native_sha256=hashlib.sha256(args.native.read_bytes()).hexdigest(),
                  media_sha256=hashlib.sha256(args.media.read_bytes()).hexdigest(),
                  stats=stats, decoded_video_frames=video_frames,
                  decoded_audio_frames=len(audio_frames), audio_nonzero=audio_nonzero,
                  generations=frames.generations, cgroup_before=before, cgroup_after=after,
                  process_rss_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  wall_with_decode_seconds=time.monotonic() - started,
                  full_room_qualified=False, broadcast=False)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('backend', 'stats', 'decoded_video_frames',
          'audio_nonzero', 'generations', 'cgroup_after')}))
    if stats['video_frames'] != 80 or video_frames != 80 or not audio_nonzero:
        raise SystemExit('incomplete finite encode/decode')


if __name__ == '__main__':
    main()
