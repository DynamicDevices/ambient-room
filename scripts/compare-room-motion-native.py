#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite saved-motion core proof; no encoder, devices, credentials or network.

Run backends separately, then require identical frame hashes in their reports.
Saved fixture/context coverage is not general room or current-scene acceptance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent / 'guest'))
from room_motion_lighting import MotionLightResponse
from room_region_motion import LinearRegionMotionResponse


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cgroup():
    relative = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines()
                    if line.startswith('0::'))
    root = Path('/sys/fs/cgroup') / relative.lstrip('/')
    result = {'path': relative}
    for name in ('cpu.max', 'cpu.stat', 'memory.max', 'memory.peak', 'memory.events',
                 'memory.swap.max', 'pids.max'):
        try:
            result[name] = (root / name).read_text().strip()
        except OSError:
            result[name] = None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=['python', 'rust'], required=True)
    parser.add_argument('--native', type=Path)
    parser.add_argument('--motion', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--scene-source', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--linear-region', action='store_true',
                        help='compare the admitted 210x90 preprojection status region')
    args = parser.parse_args()
    if args.report.exists() or not args.report.is_absolute():
        parser.error('new absolute private report path required')
    manifest = json.loads(args.motion.read_bytes())
    scene = sha(args.scene_source)
    if scene != manifest['scene_sha256']:
        raise ValueError('actual saved scene source differs from motion manifest')
    options = dict(expected_manifest_sha256=sha(args.motion), expected_scene=scene,
                   expected_geometry=manifest['geometry_sha256'], max_asset_bytes=256 * 1024 * 1024,
                   allow_fixture=True, backend=args.backend, native_executable=args.native)
    renderer = LinearRegionMotionResponse if args.linear_region else MotionLightResponse
    if args.linear_region:
        options['expected_size'] = (210, 90)
    frames = []
    cgroup_before = cgroup()
    cpu_start = time.process_time()
    started = time.monotonic()
    with renderer(args.motion, args.reference, **options) as motion:
        # Sequential arithmetic comparison only; production still uses its
        # separate preparation worker and render_selection freshness gates.
        reference = motion.detach_lighting_preparation() if args.linear_region else None
        for phase in (0, 25, 160, 319):
            for mask, color in ((0, '#ffffff'), (1, '#83c5ff'), (15, 'unknown'), (3, '#000000')):
                before = time.monotonic()
                if reference is not None:
                    reference.render(mask, color)
                    image = motion.render(mask, color, phase, prepared=reference.snapshot())
                else:
                    image = motion.render(mask, color, phase)
                frames.append(dict(phase=phase, mask=mask, color=color,
                    sha256=hashlib.sha256(image.tobytes()).hexdigest(),
                    render_seconds=time.monotonic() - before))
                if len(frames) == 1:
                    print(json.dumps(dict(phase='first-real-motion-frame', backend=args.backend,
                                          source=scene)), flush=True)
        stats = dict(motion.stats)
        reference_kernel = motion._reference._native
        reference_timing = None if reference_kernel is None else dict(reference_kernel.timing)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = dict(kind='saved-linear-region-core-only' if args.linear_region else 'saved-context-motion-core-only',
                  backend=args.backend,
                  scene_sha256=scene, motion_sha256=sha(args.motion), reference_sha256=sha(args.reference),
                  native_sha256=None if args.native is None else sha(args.native), frames=frames,
                  implementation_sha256={name: sha(Path(__file__).parent / 'guest' / name)
                      for name in ('room_motion_lighting.py', 'room_light_incremental.py',
                                   'room_native_compositor.py', 'room_compositor.py', 'room_region_motion.py')},
                  stats=stats, wall_seconds=time.monotonic() - started,
                  reference_timing=reference_timing,
                  cgroup_before=cgroup_before, cgroup_after=cgroup(),
                  self_cpu_seconds=time.process_time() - cpu_start,
                  terminated_child_cpu_seconds=children.ru_utime + children.ru_stime,
                  full_room_qualified=False, encoder_audio_tested=False, broadcast=False)
    with args.report.open('x') as out:
        json.dump(report, out, indent=2)
        out.write('\n')
    print(json.dumps(dict(backend=args.backend, frames=len(frames), report=str(args.report),
                         wall_seconds=report['wall_seconds'], stats=stats)))


if __name__ == '__main__':
    main()
