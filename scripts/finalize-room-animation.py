#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finalize a complete synthetic320-phase export and qualify local encoding.

Not a live catalogue, deployment or guest memory/CPU qualification. The video
has no audio. Keep private model fixtures outside public source publication.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import AnimationAssets, _fields, _json, _read
from room_assets import state_key


def sha(data):
    return hashlib.sha256(data).hexdigest()


def memory_fields(pid='self'):
    # Linux VmHWM resets for this executable. getrusage.ru_maxrss can retain
    # the much larger launcher's pre-exec high-water mark on this host.
    fields = {}
    try:
        for line in Path(f'/proc/{pid}/status').read_text().splitlines():
            key, _, value = line.partition(':')
            if key in ('VmRSS', 'VmHWM'):
                fields[key] = int(value.split()[0])
    except FileNotFoundError:
        pass
    return fields


def save_exact(path, data):
    if path.exists() or path.is_symlink():
        if _read(path, len(data)) != data:
            raise ValueError('existing generated result differs; refusing overwrite')
    else:
        with path.open('xb') as stream:
            stream.write(data)


def finalize(root):
    if root.is_symlink():
        raise ValueError('capture directory symlink refused')
    root = root.resolve(strict=True)
    # Actual producer dimensions/count establish these metadata bounds: capture
    # carries320small records; it has no encoded images or arbitrary blobs.
    manifest = _json(_read(root/'capture.json', 1024*1024))
    _fields(manifest, 'schema synthetic_fixture complete case scene_sha256 graphics width height exposure fps frames active baseline background completed')
    if (manifest['schema'] != 1 or manifest['synthetic_fixture'] is not True or manifest['complete'] is not True
            or manifest['case'] not in ('pets', 'race') or manifest['frames'] != 320 or manifest['fps'] != 20
            or (manifest['width'], manifest['height']) != (1920, 1080)
            or type(manifest['completed']) is not list or len(manifest['completed']) != 320):
        raise ValueError('complete original320-phase synthetic export required')
    scene_path = Path(__file__).resolve().parents[1]/'public/room3d.bundle.js'
    scene = sha(scene_path.read_bytes())
    if manifest['scene_sha256'] != scene:
        raise ValueError('capture no longer matches current served scene')
    now = 1796896800000  # Fixed synthetic epoch; timestamps are not asset state.
    from datetime import datetime, timezone
    stamp = datetime.fromtimestamp(now/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    snapshot = {'schema': 1, 'records': [{**row, 'observed_at': stamp,
                                       'expires_at': now+90000} for row in manifest['active']]}
    context = state_key(snapshot, now)
    frames = []
    for index, record in enumerate(manifest['completed']):
        _fields(record, 'file sha256 index compressed_bytes raw_bytes tiles reference_sha256 linear_max_error')
        if (type(record['index']) is not int or record['index'] != index
                or record['file'] != f'frame-{index}.json' or record['linear_max_error'] != 0):
            raise ValueError('ordered exact-phase reconstruction receipts required')
        frames.append({key: record[key] for key in ('file', 'sha256')})
    atlas = {'schema': 3, 'kind': 'ambient-room-compressed-animation', 'synthetic_fixture': True,
             'state_sha256': context, 'scene_sha256': scene,
             **{key: manifest[key] for key in ('width', 'height', 'exposure', 'fps', 'frames', 'background')},
             'frame_records': frames}
    atlas_bytes = json.dumps(atlas, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    candidate = root/'atlas-candidate.json'
    save_exact(candidate, atlas_bytes)
    options = dict(expected_state=context, expected_scene=scene, max_asset_bytes=128*1024*1024)
    try:
        AnimationAssets(candidate, **options)
    except ValueError:
        pass
    else:
        raise ValueError('fixture unexpectedly accepted by production default')
    assets = AnimationAssets(candidate, **options, allow_fixture=True)
    # Offline source qualification inspects Python's linear reference buffer.
    compositor = assets.compositor(backend='python')
    # Hashing8GB of restored full-frame references is offline qualification,
    # not a live-sender duty. Keep it outside the actual encode timing/CPU pass.
    for index, record in enumerate(manifest['completed']):
        compositor.render(assets.frame(index), index/20)
        if sha(compositor.working.astype('<f4', copy=False).tobytes()) != record['reference_sha256']:
            raise ValueError(f'full-scene reconstruction differs at phase{index}')
    proof_directory = Path(tempfile.mkdtemp(prefix='qualification-', dir=root))
    output = proof_directory/'synthetic-loop.mp4'
    peak_observed_rss_sum = child_observed_hwm = memory_samples = 0
    before_self = resource.getrusage(resource.RUSAGE_SELF)
    before_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    command = ['/usr/bin/ffmpeg', '-hide_banner', '-loglevel', 'error', '-n',
               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-video_size', '1920x1080', '-framerate', '20',
               '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-threads', '1', '-preset', 'ultrafast',
               '-tune', 'zerolatency', '-b:v', '6000000', '-maxrate', '6000000', '-bufsize', '6000000',
               '-g', '40', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output)]
    with tempfile.TemporaryFile() as errors:
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for index in range(assets.frames):
                frame = compositor.render(assets.frame(index), index/20)
                encoder.stdin.write(frame.tobytes())
                parent_memory, child_memory = memory_fields(), memory_fields(encoder.pid)
                if 'VmRSS' in parent_memory and 'VmRSS' in child_memory:
                    memory_samples += 1
                    peak_observed_rss_sum = max(peak_observed_rss_sum, parent_memory['VmRSS']+child_memory['VmRSS'])
                    child_observed_hwm = max(child_observed_hwm, child_memory.get('VmHWM', 0))
            encoder.stdin.close()
            if encoder.wait(timeout=30):
                errors.seek(0)
                raise RuntimeError(f'local encoding failed: {errors.read(2048).decode(errors="replace")}')
        finally:
            if encoder.poll() is None:
                encoder.kill()
                encoder.wait()
            if not encoder.stdin.closed:
                encoder.stdin.close()
    elapsed = time.monotonic()-started
    after_self = resource.getrusage(resource.RUSAGE_SELF)
    after_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = sum((after_self.ru_utime-before_self.ru_utime, after_self.ru_stime-before_self.ru_stime,
               after_child.ru_utime-before_child.ru_utime, after_child.ru_stime-before_child.ru_stime))
    probe = json.loads(subprocess.check_output(['/usr/bin/ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-count_frames', '-show_entries', 'stream=codec_name,width,height,avg_frame_rate,nb_read_frames',
        '-of', 'json', str(output)], timeout=30))['streams'][0]
    if probe != {'codec_name': 'h264', 'width': 1920, 'height': 1080, 'avg_frame_rate': '20/1', 'nb_read_frames': '320'}:
        raise ValueError('decoded output does not match complete20fps cycle')
    # Full-frame-reference proof across every decoded asset, plus a real finite
    # codec/decode pass. Neither implies perceptual or deployed acceptance.
    save_exact(root/'atlas.json', atlas_bytes)
    result = {'schema': 1, 'synthetic_fixture': True, 'case': manifest['case'], 'scene_sha256': scene,
              'atlas_sha256': sha(atlas_bytes), 'host': 'Framework-local', 'frames': 320, 'video_seconds': 16,
              'sample_hz': 20, 'output_fps': 20, 'full_reference_hashes_matched': 320,
              'fixture_rejected_by_default': True, 'audio': False, 'network': False, 'paced': False,
              'guest_resource_acceptance': False, 'live_acceptance': False, 'visual_acceptance': False,
              'wall_seconds': round(elapsed, 4), 'unpaced_fps': round(320/elapsed, 2),
              'combined_cpu_seconds_per_video_second': round(cpu/16, 4),
              'python_linux_vmhwm_kib': memory_fields().get('VmHWM'),
              'encoder_observed_vmhwm_kib': child_observed_hwm,
              'max_observed_python_plus_encoder_rss_kib': peak_observed_rss_sum,
              'memory_samples': memory_samples,
              'rusage_python_inherited_peak_kib': after_self.ru_maxrss,
              'rusage_children_inherited_peak_kib': after_child.ru_maxrss,
              'memory_note': 'Linux process figures/sampled RSS sums are not actual guest cgroup acceptance; child samples may miss tail allocations. rusage peaks include launcher history.',
              'encoded': probe, 'output': str(output), 'output_bytes': output.stat().st_size}
    save_exact(proof_directory/'local-encode-proof.json', (json.dumps(result, indent=2)+'\n').encode())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    arguments = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite offline proof exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(finalize(arguments.capture), separators=(',', ':')))
    finally:
        signal.alarm(0)
