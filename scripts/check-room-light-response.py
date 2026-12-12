#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite frozen-pose light transitions, full-reference and encoding proof.

No animation catalogue, audio, network or actual guest acceptance is implied.
"""
import argparse
from datetime import datetime, timezone
import importlib.util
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
from room_animation_assets import _json, _read, _sha
from room_compositor import display_rgb
from room_light_response import load_light_response, response_key


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


diagnostic = module('light_diagnostic', 'check-room-light-interactions.py')
qualification = module('animation_qualification', 'finalize-room-animation.py')


def main(capture, response_path, *, scene_bundle=None):
    source, files = diagnostic.read_capture(capture, scene_bundle=scene_bundle)
    now = 1796896800000
    stamp = datetime.fromtimestamp(now/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    snapshot = {'schema': 1, 'records': [{**row, 'observed_at': stamp, 'expires_at': now+90000} for row in source['active']]}
    options = dict(expected_geometry=response_key(snapshot, now), expected_scene=source['scene_sha256'],
                   expected_seconds=source['seconds'], max_asset_bytes=128*1024*1024)
    try:
        load_light_response(response_path, **options)
    except ValueError:
        pass
    else:
        raise ValueError('diagnostic pose unexpectedly accepted as production assets')
    response = load_light_response(response_path, **options, allow_fixture=True)
    print(json.dumps({'phase': 'response-ready', 'case': source['case'], 'frozen_pose': True}), flush=True)
    heldouts = [(row, record, path) for row, record, path in zip(source['rows'], source['completed'], files) if not row['basis']]
    comparisons = []
    for row, record, path in heldouts:
        output = response.render(row['mask'], row['color'])
        payload = _read(path, 1920*1080*8)
        if _sha(payload) != record['sha256']:
            raise ValueError('comparison reference changed')
        rgba = np.frombuffer(payload, dtype='<f2').reshape(1080, 1920, 4)
        maximum, over_one = 0, 0
        for y in range(0, 1080, 32):
            strip = rgba[y:y+32]
            if not np.isfinite(strip).all() or not (strip[:, :, 3] == 1).all():
                raise ValueError('finite opaque original reference required')
            reference = display_rgb(strip[:, :, :3].astype(np.float32), response.exposure)
            difference = np.abs(output[y:y+32].astype(np.int16)-reference.astype(np.int16))
            maximum = max(maximum, int(difference.max()))
            over_one += int((difference > 1).any(axis=2).sum())
        comparisons.append({'id': row['id'], 'display_max_error': maximum, 'pixels_over_1': over_one})
        del payload, rgba
    # Do not silently bless a packed implementation that differs from the
    # already measured diagnostic. This is a regression comparison, not a new
    # agent-invented tolerance for the ultimate live stream.
    original = _json(_read(capture/'interaction-errors.json', 1024*1024))
    if any(row['display_max_error'] > original['heldouts'][row['id']]['display_max_error']
           or row['pixels_over_1'] > original['heldouts'][row['id']]['pixels_over_1'] for row in comparisons):
        raise ValueError('packed response regressed from source-bound diagnostic')
    print(json.dumps({'phase': 'reference-ready', 'cases': len(comparisons)}), flush=True)
    destination = Path(tempfile.mkdtemp(prefix='qualification-', dir=response_path.parent))
    video = destination/'light-transitions.mp4'
    command = ['/usr/bin/ffmpeg', '-hide_banner', '-loglevel', 'error', '-n', '-f', 'rawvideo',
        '-pix_fmt', 'rgb24', '-video_size', '1920x1080', '-framerate', '20', '-i', 'pipe:0', '-an',
        '-c:v', 'libx264', '-threads', '1', '-preset', 'ultrafast', '-tune', 'zerolatency',
        '-b:v', '6000000', '-maxrate', '6000000', '-bufsize', '6000000', '-g', '40',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video)]
    before_self, before_child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    transitions, peak_sum, samples = [], 0, 0
    with tempfile.TemporaryFile() as errors:
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for index in range(240):
                row = heldouts[index//20][0]
                change_started = time.monotonic()
                output = response.render(row['mask'], row['color'])
                if index % 20 == 0:
                    transitions.append(time.monotonic()-change_started)
                encoder.stdin.write(output.tobytes())
                if index == 0:
                    print(json.dumps({'phase': 'encoder-ready', 'frame': 0}), flush=True)
                parent, child = qualification.memory_fields(), qualification.memory_fields(encoder.pid)
                if 'VmRSS' in parent and 'VmRSS' in child:
                    samples += 1
                    peak_sum = max(peak_sum, parent['VmRSS']+child['VmRSS'])
            encoder.stdin.close()
            if encoder.wait(timeout=30):
                errors.seek(0)
                raise RuntimeError(errors.read(2048).decode(errors='replace'))
        finally:
            if encoder.poll() is None:
                encoder.kill()
                encoder.wait()
            if not encoder.stdin.closed:
                encoder.stdin.close()
    elapsed = time.monotonic()-started
    after_self, after_child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = sum((after_self.ru_utime-before_self.ru_utime, after_self.ru_stime-before_self.ru_stime,
               after_child.ru_utime-before_child.ru_utime, after_child.ru_stime-before_child.ru_stime))
    probe = json.loads(subprocess.check_output(['/usr/bin/ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-count_frames', '-show_entries', 'stream=codec_name,width,height,avg_frame_rate,nb_read_frames',
        '-of', 'json', str(video)], timeout=30))['streams'][0]
    if probe != dict(codec_name='h264', width=1920, height=1080, avg_frame_rate='20/1', nb_read_frames='240'):
        raise ValueError('actual encoded/decode frame contract failed')
    result = dict(schema=1, synthetic_fixture=True, frozen_pose=True, case=source['case'],
                  codec=response.codec, response_kind=response.kind, response_manifest_sha256=response.manifest_sha256,
                  scene_sha256=source['scene_sha256'], geometry_sha256=options['expected_geometry'],
                  full_reference_cases=len(comparisons), max_display_error=max(row['display_max_error'] for row in comparisons),
                  pixels_over_1=sum(row['pixels_over_1'] for row in comparisons),
                  frames=240, video_seconds=12, output_fps=20, lamp_color_changes=12,
                  max_transition_seconds=max(transitions), mean_transition_seconds=sum(transitions)/len(transitions),
                  wall_seconds=elapsed, unpaced_fps=240/elapsed, combined_cpu_seconds_per_video_second=cpu/12,
                  python_linux_vmhwm_kib=qualification.memory_fields().get('VmHWM'),
                  max_observed_python_plus_encoder_rss_kib=peak_sum, memory_samples=samples,
                  paced=False, audio=False, network=False, moving_geometry=False,
                  guest_resource_acceptance=False, live_acceptance=False, encoded=probe, output=str(video))
    qualification.save_exact(destination/'response-encode-proof.json', (json.dumps(result, indent=2)+'\n').encode())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('response', type=Path)
    parser.add_argument('--scene-bundle', type=Path, help='Exact saved candidate; defaults to the frozen served bundle')
    arguments = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite response qualification exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(arguments.capture, arguments.response, scene_bundle=arguments.scene_bundle), separators=(',', ':')))
    finally:
        signal.alarm(0)
