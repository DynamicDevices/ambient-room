#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite, single-CPU local proof of off-writer lighting preparation.

Existing veryfast/two-thread encoder settings, original AAC, unchanged2s lag
guard. Frozen geometry only; no network, actual guest or audience acceptance.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _json, _read
from room_light_response import load_light_response
from room_prepare import LatestLightingPreparer


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


qualification = module('animation_qualification', 'finalize-room-animation.py')


def audio_hashes(path):
    result = json.loads(subprocess.check_output(['/usr/bin/ffprobe', '-v', 'error', '-select_streams', 'a:0',
        '-show_packets', '-show_data_hash', 'sha256', '-show_entries', 'packet=data_hash', '-of', 'json',
        str(path)], timeout=30))
    return [packet['data_hash'] for packet in result['packets']]


def main(response_path, media):
    # Test-specific affinity, inherited by the worker/encoder; no host service
    # or global resource setting is changed. Not a cgroup quota equivalence.
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    manifest = _json(_read(response_path, 1024*1024))
    scene = Path(__file__).resolve().parents[1]/'public/room3d.bundle.js'
    if hashlib.sha256(scene.read_bytes()).hexdigest() != manifest['scene_sha256']:
        raise ValueError('response no longer matches current served scene')
    response = load_light_response(response_path, expected_geometry=manifest['geometry_sha256'],
        expected_scene=manifest['scene_sha256'], expected_seconds=manifest['seconds'],
        max_asset_bytes=128*1024*1024, allow_fixture=True)
    source_audio = audio_hashes(media)
    if not source_audio:
        raise ValueError('original AAC packet source missing')
    worker = LatestLightingPreparer(response)
    worker.start()
    source_rows = [(0, '#ffffff'), (1, '#83c5ff'), (8, '#44dbac'), (5, '#808080'),
                   (10, '#00ff80'), (15, '#cbaa37'), (15, 'unknown'), (3, 'unknown')]
    duration, count = 16, 320
    worker.request(*source_rows[0], valid_until=time.monotonic()+duration+30)
    if not worker.wait_current(10).current:
        worker.close(10)
        raise RuntimeError('lighting startup did not reach a current prepared frame')
    print(json.dumps({'phase': 'lighting-ready', 'cpu_affinity_count': 1}), flush=True)
    destination = Path(tempfile.mkdtemp(prefix='paced-qualification-', dir=response_path.parent))
    output = destination/'paced-lighting.flv'
    command = ['/usr/bin/ffmpeg', '-hide_banner', '-loglevel', 'error', '-n', '-f', 'rawvideo',
        '-pix_fmt', 'rgb24', '-video_size', '1920x1080', '-framerate', '20', '-i', 'pipe:0',
        '-stream_loop', '-1', '-i', str(media), '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'copy',
        '-c:v', 'libx264', '-threads', '2', '-preset', 'veryfast', '-tune', 'zerolatency',
        '-b:v', '5500000', '-x264-params', 'bitrate=5500:vbv-maxrate=5500:vbv-bufsize=11000:nal-hrd=cbr:filler=1:keyint=40:min-keyint=40:scenecut=0:bframes=0',
        '-pix_fmt', 'yuv420p', '-t', str(duration), '-f', 'flv', str(output)]
    before_self, before_child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    previous_write = None
    max_lag = max_gap = 0.
    peak_sum = samples = pending_frames = 0
    served, requested_at, latencies = {}, {}, {}
    encoder_ready = False
    with tempfile.TemporaryFile() as errors:
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for index in range(count):
                video_time = index/20
                if index:
                    delay = started+video_time-time.monotonic()
                    if delay > 0:
                        time.sleep(delay)
                    max_lag = max(max_lag, time.monotonic()-started-video_time)
                    if max_lag > 2.:
                        raise RuntimeError('encoder cannot sustain real time')
                if index and index % 40 == 0:
                    mask, color = source_rows[index//40]
                    version = worker.request(mask, color, valid_until=time.monotonic()+duration+30)
                    requested_at[version] = time.monotonic()
                selection = worker.selection()
                if selection.failure is not None or selection.frame is None:
                    raise RuntimeError('no valid prepared lighting frame')
                pending_frames += not selection.current
                frame = selection.frame
                encoder.stdin.write(frame.image.tobytes())
                written_at = time.monotonic()
                served[frame.request.version] = served.get(frame.request.version, 0)+1
                if frame.request.version in requested_at and frame.request.version not in latencies:
                    latencies[frame.request.version] = written_at-requested_at[frame.request.version]
                if previous_write is not None:
                    max_gap = max(max_gap, written_at-previous_write)
                previous_write = written_at
                if index == 0:
                    # Match existing sender's bounded startup exclusion; actual
                    # media activity is checked below, not inferred from Popen.
                    started = written_at
                if not encoder_ready and output.exists() and output.stat().st_size > 0:
                    print(json.dumps({'phase': 'encoder-ready', 'frame': index}), flush=True)
                    encoder_ready = True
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
            worker.close(10)
    elapsed = time.monotonic()-started
    after_self, after_child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = sum((after_self.ru_utime-before_self.ru_utime, after_self.ru_stime-before_self.ru_stime,
               after_child.ru_utime-before_child.ru_utime, after_child.ru_stime-before_child.ru_stime))
    # Keep decisive data even when a finite acceptance check fails. Do not
    # blindly rerun a failed encode merely to recover its missing diagnostics.
    metrics = dict(served=served, latencies=latencies, worker=worker.counts(),
                   max_lag_seconds=max_lag, max_frame_write_gap_seconds=max_gap,
                   wall_seconds=elapsed, combined_cpu_seconds_per_video_second=cpu/duration,
                   output=str(output))
    qualification.save_exact(destination/'pacing-metrics.json', (json.dumps(metrics, indent=2)+'\n').encode())
    if not encoder_ready or len(served) != len(source_rows) or len(latencies) != len(source_rows)-1:
        raise ValueError('not every requested lighting generation reached the encoder')
    streams = json.loads(subprocess.check_output(['/usr/bin/ffprobe', '-v', 'error', '-count_frames',
        '-show_entries', 'stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,sample_rate,channels',
        '-of', 'json', str(output)], timeout=30))['streams']
    video = next(row for row in streams if row['codec_type'] == 'video')
    audio = next(row for row in streams if row['codec_type'] == 'audio')
    if (video['codec_name'], video['width'], video['height'], video['avg_frame_rate'], video['nb_read_frames']) != ('h264', 1920, 1080, '20/1', '320'):
        raise ValueError('actual encoded/decode video contract failed')
    if (audio['codec_name'], audio['sample_rate'], audio['channels']) != ('aac', '48000', 1):
        raise ValueError('original audio format was not retained')
    output_audio = audio_hashes(output)
    original_set = set(source_audio)
    if not output_audio or not all(item in original_set for item in output_audio):
        raise ValueError('output audio packet bytes differ from original gentle AAC')
    offsets = [index for index, item in enumerate(source_audio) if item == output_audio[0]]
    exact_loop = any(all(item == source_audio[(index+offset) % len(source_audio)] for index, item in enumerate(output_audio)) for offset in offsets)
    pcm = subprocess.check_output(['/usr/bin/ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', str(output),
        '-map', '0:a:0', '-f', 'f32le', '-acodec', 'pcm_f32le', 'pipe:1'], timeout=30)
    decoded_audio = np.frombuffer(pcm, dtype='<f4')
    if not len(decoded_audio) or not np.isfinite(decoded_audio).all() or not (np.abs(decoded_audio) > 0).any():
        raise ValueError('original audio did not decode to real nonzero samples')
    result = dict(schema=1, synthetic_fixture=True, frozen_pose=True, paced=True,
        response_kind=response.kind, response_manifest_sha256=response.manifest_sha256,
        response_stats=dict(getattr(response, 'stats', {})),
        cpu_affinity_count=1, affinity_is_not_actual_guest_cgroup=True, encoder_preset='veryfast', encoder_threads=2,
        unchanged_lag_guard_seconds=2., max_lag_seconds=max_lag, max_frame_write_gap_seconds=max_gap,
        frames=count, output_fps=20, video_seconds=duration, wall_seconds=elapsed,
        combined_cpu_seconds_per_video_second=cpu/duration,
        lighting_generations_encoded=len(served), pending_frames=pending_frames,
        max_request_to_frame_write_seconds=max(latencies.values()),
        mean_request_to_frame_write_seconds=sum(latencies.values())/len(latencies),
        worker=worker.counts(), source_audio_packets=len(source_audio), output_audio_packets=len(output_audio),
        audio_packets_from_original=True, audio_packet_loop_exact=exact_loop,
        decoded_audio_peak=float(np.max(np.abs(decoded_audio))),
        decoded_audio_rms=float(np.sqrt(np.mean(decoded_audio.astype(np.float64)**2))),
        python_linux_vmhwm_kib=qualification.memory_fields().get('VmHWM'),
        max_observed_python_plus_encoder_rss_kib=peak_sum, memory_samples=samples,
        network=False, moving_geometry=False, guest_resource_acceptance=False, live_acceptance=False,
        listener_acceptance=False, output=str(output))
    qualification.save_exact(destination/'paced-proof.json', (json.dumps(result, indent=2)+'\n').encode())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('response', type=Path)
    parser.add_argument('--media', type=Path, required=True)
    arguments = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite paced proof exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(arguments.response, arguments.media), separators=(',', ':')))
    finally:
        signal.alarm(0)
