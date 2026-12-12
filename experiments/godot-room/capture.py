#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""One finite offline comparison inside the separately established sandbox.

This program does not establish isolation, grant authority or qualify streaming.
It requires the reviewed system-managed cgroup and never invokes sudo itself.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(engine, directory):
    engine, directory = Path(engine), Path(directory)
    group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines()
                 if row.startswith('0::'))
    control = Path('/sys/fs/cgroup')/group.lstrip('/')
    if (control/'memory.max').read_text().strip() != '536870912':
        raise ValueError('512MiB cgroup required')
    if (control/'memory.swap.max').read_text().strip() != '0':
        raise ValueError('swap must remain disabled')
    if (control/'pids.max').read_text().strip() != '32' or len(os.sched_getaffinity(0)) > 2:
        raise ValueError('at most two CPUs and TasksMax32 required')
    status = dict(row.split(':', 1) for row in Path('/proc/self/status').read_text().splitlines() if ':' in row)
    if int(status['CapBnd'].strip(), 16) != 0 or status['NoNewPrivs'].strip() != '1':
        raise ValueError('empty capabilities and no-new-privileges required')
    sources = {name: sha(directory/name) for name in ('project.godot', 'room.gd', 'room.tscn')}
    command = ['/usr/bin/xvfb-run', '-a', '-s', '-screen 0 1920x1080x24 -nolisten tcp',
               str(engine), '--path', str(directory), '--rendering-method', 'gl_compatibility',
               '--rendering-driver', 'opengl3', '--audio-driver', 'Dummy',
               '--write-movie', str(directory/'trial.avi'), '--fixed-fps', '20', '--quit-after', '240']
    started = time.monotonic()
    with (directory/'trial.log').open('xb') as log:
        child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            code = child.wait(timeout=75)
        except BaseException:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)
            raise
    lines = (directory/'trial.log').read_text().splitlines()
    events = []
    for line in lines:
        if line.startswith('{'):
            events.append(json.loads(line))
    ready = [row for row in events if row.get('event') == 'scene_ready']
    lamps = [row for row in events if row.get('event') == 'lamp_fixture']
    samples = [row for row in events if row.get('event') == 'frame_sample']
    result = dict(exit_code=code, elapsed_seconds=time.monotonic()-started,
                  scene_ready=bool(ready), lamp_changes=lamps, samples=samples,
                  engine_sha256=sha(engine), sources=sources, cpu_affinity=sorted(os.sched_getaffinity(0)),
                  memory_peak_bytes=int((control/'memory.peak').read_text()),
                  memory_events=(control/'memory.events').read_text(),
                  pids_events=(control/'pids.events').read_text(),
                  pids_peak=(control/'pids.peak').read_text().strip() if (control/'pids.peak').exists() else None,
                  cpu_stat=(control/'cpu.stat').read_text(),
                  cgroup=str(control), movie_decoded=False, container_qualified=False,
                  continuous_stream_qualified=False)
    with (directory/'capture.json').open('x') as stream:
        json.dump(result, stream, indent=2)
    if (code or not ready or len(lamps) < 2 or not samples or
            max(row['bounces'] for row in samples) == 0 or
            any('ERROR:' in row for row in lines)):
        raise ValueError('actual scene/lamp/physics capture failed; inspect retained trial.log/capture.json')
    print(json.dumps({key: value for key, value in result.items() if key not in ('samples', 'sources')}, separators=(',', ':')))


if __name__ == '__main__':
    main(*sys.argv[1:])
