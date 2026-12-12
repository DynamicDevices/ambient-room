#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite motion-loader reference and paced encode diagnostic.

Optional bounded lighting changes use the latest-only worker while motion runs.
NOT complete motion, actual guest, network, listener or full-room acceptance.
--reference-only checks all explicitly supplied poses without an encoding trial.
--reference-progress saves an exact-plan prefix and yields between poses after150s.
--full-cycle encodes every20Hz phase using already-complete reference progress.
"""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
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
from room_animation_assets import _json, _read, _sha
from room_compositor import display_rgb
from room_light_response import response_key
from room_motion_lighting import MotionLightResponse
from room_prepare import LatestLightingPreparer


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


diagnostic = module('light_diagnostic', 'check-room-light-interactions.py')
qualification = module('animation_qualification', 'finalize-room-animation.py')
progress_module = module('motion_reference_progress', 'room-motion-reference-progress.py')
workspaces = module('motion_capture_workspaces', 'room-capture-workspace.py')


def compare_reference_phase(response, phase, capture, manifest, *, scene_bundle):
    comparisons = []
    with workspaces.capture_workspace(capture, scene_bundle=scene_bundle) as ready:
        source, files = diagnostic.read_capture(ready, scene_bundle=scene_bundle)
        phase_data = response._phase(phase['index'])
        if (phase_data['source_capture_sha256'] != _sha(_read(ready/'capture.json', 1024*1024))
                or source['seconds'] != phase['seconds']):
            raise ValueError('exact matching phase source required')
        now = 1796896800000
        stamp = datetime.fromtimestamp(now/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        snapshot = dict(schema=1, records=[{**row, 'observed_at': stamp, 'expires_at': now+90000} for row in source['active']])
        if source['scene_sha256'] != manifest['scene_sha256'] or response_key(snapshot, now) != manifest['geometry_sha256']:
            raise ValueError('phase source/context mismatch')
        for row, record, file in zip(source['rows'], source['completed'], files):
            if row['basis']:
                continue
            image = response.render(row['mask'], row['color'], phase['index'])
            payload = _read(file, 1920*1080*8)
            if _sha(payload) != record['sha256']:
                raise ValueError('held-out source changed')
            rgba = np.frombuffer(payload, dtype='<f2').reshape(1080, 1920, 4)
            maximum = over_one = 0
            for y in range(0, 1080, 32):
                original = display_rgb(rgba[y:y+32, :, :3].astype(np.float32), response._reference.exposure)
                delta = np.abs(image[y:y+32].astype(np.int16)-original.astype(np.int16))
                maximum = max(maximum, int(delta.max()))
                over_one += int(np.any(delta > 1, axis=2).sum())
            comparisons.append(dict(index=phase['index'], id=row['id'], max_display_error=maximum, pixels_over_1=over_one))
            del payload, rgba
    # No receipt may be committed until temporary recovery cleanup succeeds.
    return comparisons


def runtime_phase_indices(manifest, full_cycle=False):
    phases = manifest['phases']
    indices = [row['index'] for row in phases]
    if full_cycle:
        if (manifest.get('complete_cycle') is not True or len(indices) != 320
                or any(type(index) is not int for index in indices)
                or indices != list(range(320))
                or any(row['seconds'] != index/20 for index, row in enumerate(phases))):
            raise ValueError('full-cycle encoding requires every exact ordered20Hz phase')
        return tuple(indices)
    if len(indices) != 2:
        raise ValueError('default diagnostic is explicitly for two phases')
    return tuple(indices[index % 2] for index in range(320))


def reference_renderer_identity(backend,native_executable):
    if backend not in ('python','rust'):
        raise ValueError('explicit Python or Rust reference backend required')
    if backend=='python':
        if native_executable is not None:raise ValueError('Python reference cannot select a native executable')
        return dict(backend='python'),None
    if native_executable is None or not Path(native_executable).is_absolute():
        raise ValueError('Rust reference requires an absolute native executable')
    native_executable=Path(native_executable)
    identity=dict(backend='rust',executable=str(native_executable),
                  native_sha256=_sha(_read(native_executable,256*1024*1024)))
    return dict(backend='rust',native_executable=native_executable),identity


def main(path, reference_path, captures, media, lighting_changes=False, reference_only=False,
         reference_progress=None, *, clock=time.monotonic, full_cycle=False, scene_bundle=None,
         reference_backend='python',native_executable=None):
    if reference_backend!='python' and not reference_only:
        raise ValueError('native backend here is reference-only; use the native single-writer encoder entrypoint')
    renderer_options,identity=reference_renderer_identity(reference_backend,native_executable)
    with ExitStack() as cleanup:
        result=_main(path,reference_path,captures,media,lighting_changes,reference_only,
            reference_progress,clock=clock,full_cycle=full_cycle,scene_bundle=scene_bundle,
            renderer_options=renderer_options,renderer_identity=identity,cleanup=cleanup)
        if identity is not None and _sha(_read(native_executable,256*1024*1024))!=identity['native_sha256']:
            raise ValueError('native reference executable changed during qualification')
        return result


def _main(path, reference_path, captures, media, lighting_changes, reference_only,
          reference_progress, *, clock, full_cycle, scene_bundle, renderer_options,
          renderer_identity,cleanup):
    if full_cycle and (reference_only or reference_progress is None):
        raise ValueError('full-cycle encoding needs previously completed reference progress')
    if reference_progress is not None and not reference_only and not full_cycle:
        raise ValueError('reference checkpoints are not encoding acceptance')
    manifest_bytes = _read(path, 1024*1024)
    manifest = _json(manifest_bytes)
    if reference_only and lighting_changes:
        raise ValueError('reference-only is not a lighting-change encoding trial')
    phase_indices = None if reference_only else runtime_phase_indices(manifest, full_cycle)
    if len(captures) != len(manifest['phases']):
        raise ValueError('one exact source capture per manifest phase required')
    # Check even when complete reference receipts would skip every capture.
    # A caller-supplied digest or old checkpoint never replaces actual bytes.
    diagnostic.verify_scene_bundle(manifest['scene_sha256'], scene_bundle)
    options = dict(expected_manifest_sha256=_sha(manifest_bytes), expected_scene=manifest['scene_sha256'],
        expected_geometry=manifest['geometry_sha256'], max_asset_bytes=(256 if lighting_changes else 192)*1024*1024,
        **renderer_options)
    try:
        unqualified=MotionLightResponse(path, reference_path, **options)
    except ValueError:
        pass
    else:
        unqualified.close()
        raise ValueError('partial fixture was accepted as production assets')
    response = MotionLightResponse(path, reference_path, **options, allow_fixture=True)
    cleanup.callback(response.close)
    print(json.dumps(dict(phase='motion-loader-ready', complete_cycle=manifest['complete_cycle'])), flush=True)
    progress = None
    deadline = clock()+150
    if reference_progress is not None:
        phases = []
        for capture, phase in zip(captures, manifest['phases']):
            payload = _read(capture/'capture.json', 1024*1024)
            source = _json(payload)
            phases.append(dict(index=phase['index'], capture_sha256=_sha(payload),
                case_ids=[row['id'] for row in source['rows'] if not row['basis']]))
        implementation = [Path(__file__), Path(__file__).with_name('room-motion-reference-progress.py'),
            Path(__file__).with_name('check-room-light-interactions.py')]
        implementation += [Path(__file__).with_name(name) for name in
            ('room-capture-workspace.py', 'room-light-capture-archive.py',
             'room-monitor-capture-archive.py', 'retire-room-light-capture.py',
             'pack-room-motion-light-response.py')]
        implementation += [Path(__file__).parent/'guest'/name for name in
            ('room_animation_assets.py', 'room_compositor.py', 'room_light_response.py',
             'room_light_incremental.py', 'room_motion_lighting.py', 'room_lz4.py', 'room_state.py')]
        if renderer_identity is not None:
            implementation.append(Path(__file__).parent/'guest/room_native_compositor.py')
        plan = dict(schema=1, kind='ambient-room-motion-reference-plan',
            motion_manifest_sha256=_sha(manifest_bytes),
            reference_manifest_sha256=_sha(_read(reference_path, 1024*1024)),
            implementation_sha256={file.name: _sha(file.read_bytes()) for file in implementation}, phases=phases)
        if renderer_identity is not None:plan['reference_renderer']=renderer_identity
        progress = progress_module.ReferenceProgress(reference_progress, plan)
        if full_cycle and not progress.complete:
            raise ValueError('complete exact-plan reference receipts required before full-cycle encoding')
    comparisons = [] if progress is None else list(progress.comparisons)
    for capture, phase in zip(captures, manifest['phases']):
        if progress is not None and phase['index'] in progress.completed:
            continue
        first_comparison = len(comparisons)
        comparisons.extend(compare_reference_phase(response, phase, capture, manifest, scene_bundle=scene_bundle))
        if progress is not None:
            progress.commit(phase['index'], comparisons[first_comparison:])
            if not progress.complete and clock() >= deadline:
                return dict(schema=1, reference_only=True, complete=False, reference_progress=str(progress.directory),
                    captured_phases=len(manifest['phases']), checked_phases=len(progress.completed),
                    reference_cases=len(comparisons),reference_renderer=renderer_identity or dict(backend='python'),
                    guest_resource_acceptance=False, live_acceptance=False)
    destination = progress.directory if reference_only and progress is not None else Path(tempfile.mkdtemp(prefix='runtime-diagnostic-', dir=path.parent))
    qualification.save_exact(destination/'reference-comparisons.json', (json.dumps(comparisons, indent=2)+'\n').encode())
    if reference_only:
        result = dict(schema=1, synthetic_fixture=True, reference_only=True, complete=True, paced=False, encoded=False,
            reference_renderer=renderer_identity or dict(backend='python'),
            motion_manifest_sha256=response.manifest_sha256, pose_indices=[row['index'] for row in manifest['phases']],
            reference_cases=len(comparisons), max_display_error=max(row['max_display_error'] for row in comparisons),
            pixels_over_1=sum(row['pixels_over_1'] for row in comparisons),
            reference_passed=all(row['max_display_error'] <= 1 and row['pixels_over_1'] == 0 for row in comparisons),
            complete_cycle=manifest['complete_cycle'], guest_resource_acceptance=False, live_acceptance=False,
            proof=str(destination/'reference-proof.json'))
        qualification.save_exact(destination/'reference-proof.json', (json.dumps(result, indent=2)+'\n').encode())
        if result['max_display_error'] > 1 or result['pixels_over_1']:
            raise ValueError('motion references failed; saved proof: '+str(destination/'reference-proof.json'))
        return result
    print(json.dumps(dict(phase='motion-references-ready', cases=len(comparisons),
        max_display_error=max(row['max_display_error'] for row in comparisons))), flush=True)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    source_rows = [(0, '#ffffff'), (1, '#83c5ff'), (8, '#44dbac'), (5, '#808080'),
                   (10, '#00ff80'), (15, '#cbaa37'), (15, 'unknown'), (3, 'unknown')]
    worker = None
    if lighting_changes:
        worker = LatestLightingPreparer(response.detach_lighting_preparation())
        worker.start()
        worker.request(*source_rows[0], valid_until=time.monotonic()+46)
        if not worker.wait_current(10).current:
            worker.close(10)
            raise RuntimeError('lighting startup did not reach a current prepared reference')
    else:
        response.render(15, '#cbaa37', manifest['phases'][0]['index'])
    output = destination/'motion-lighting.flv'
    command = ['/usr/bin/ffmpeg', '-hide_banner', '-loglevel', 'error', '-n', '-f', 'rawvideo',
        '-pix_fmt', 'rgb24', '-video_size', '1920x1080', '-framerate', '20', '-i', 'pipe:0',
        '-stream_loop', '-1', '-i', str(media), '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'copy',
        '-c:v', 'libx264', '-threads', '2', '-preset', 'veryfast', '-tune', 'zerolatency',
        '-b:v', '5500000', '-x264-params', 'bitrate=5500:vbv-maxrate=5500:vbv-bufsize=11000:nal-hrd=cbr:filler=1:keyint=40:min-keyint=40:scenecut=0:bframes=0',
        '-pix_fmt', 'yuv420p', '-t', '16', '-f', 'flv', str(output)]
    before_self, before_child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    max_lag = max_compose = peak_rss = 0
    written = 0
    written_phases = []
    served, requested_at, latencies = {}, {}, {}
    pending_frames = 0
    failure = None
    with tempfile.TemporaryFile() as errors:
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for index in range(320):
                delay = start+index/20-time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                max_lag = max(max_lag, time.monotonic()-start-index/20)
                if max_lag > 2:
                    raise RuntimeError('motion cannot sustain real time within unchanged lag guard')
                if worker is not None and index and index % 40 == 0:
                    version = worker.request(*source_rows[index//40], valid_until=time.monotonic()+46)
                    requested_at[version] = time.monotonic()
                compose_start = time.monotonic()
                phase_index = phase_indices[index]
                if worker is None:
                    image = response.render(15, '#cbaa37', phase_index)
                else:
                    selection = worker.selection()
                    image = response.render_selection(selection, phase_index)
                    pending_frames += not selection.current
                max_compose = max(max_compose, time.monotonic()-compose_start)
                encoder.stdin.write(image.tobytes())
                if worker is not None:
                    version = selection.frame.request.version
                    served[version] = served.get(version, 0)+1
                    if version in requested_at and version not in latencies:
                        latencies[version] = time.monotonic()-requested_at[version]
                written += 1
                written_phases.append(phase_index)
                if written == 10 and output.exists() and output.stat().st_size > 0 and encoder.poll() is None:
                    print(json.dumps(dict(phase='motion-encoder-ready', frame=index)), flush=True)
                peak_rss = max(peak_rss, sum(qualification.memory_fields(pid).get('VmRSS', 0) for pid in (os.getpid(), encoder.pid)))
            encoder.stdin.close()
            if encoder.wait(timeout=30) != 0:
                raise RuntimeError('motion encoder failed')
        except Exception as error:
            failure = type(error).__name__+': '+str(error)
            if encoder.poll() is None:
                encoder.kill()
            encoder.wait(timeout=10)
        finally:
            if not encoder.stdin.closed:
                encoder.stdin.close()
            if worker is not None:
                worker.close(10)
    after_self, after_child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = sum((after_self.ru_utime-before_self.ru_utime, after_self.ru_stime-before_self.ru_stime,
               after_child.ru_utime-before_child.ru_utime, after_child.ru_stime-before_child.ru_stime))
    result = dict(schema=1, synthetic_fixture=True, two_phase_diagnostic=not full_cycle, complete_cycle=False,
        full_cycle_requested=full_cycle, encoded_phase_indices=written_phases,
        motion_manifest_sha256=response.manifest_sha256, fixed_lighting=not lighting_changes, paced=True,
        lighting_generations_encoded=len(served), request_to_write_seconds=latencies, pending_frames=pending_frames,
        worker=None if worker is None else worker.counts(),
        implementation_sha256={name: _sha((Path(__file__).parent/'guest'/name).read_bytes())
                               for name in ('room_motion_lighting.py', 'room_light_incremental.py', 'room_prepare.py')},
        cpu_affinity_count=1, actual_guest_cgroup=False, unchanged_lag_guard_seconds=2,
        frames_written=written, max_lag_seconds=max_lag, max_compose_seconds=max_compose,
        wall_seconds=time.monotonic()-start, combined_cpu_seconds_per_video_second=cpu/16,
        max_observed_python_plus_encoder_rss_kib=peak_rss, response_stats=response.stats,
        max_display_error=max(row['max_display_error'] for row in comparisons),
        pixels_over_1=sum(row['pixels_over_1'] for row in comparisons), failure=failure,
        audio_packets_verified=False, listener_acceptance=False, network=False,
        guest_resource_acceptance=False, live_acceptance=False, output=str(output))
    qualification.save_exact(destination/'runtime-metrics.json', (json.dumps(result, indent=2)+'\n').encode())
    if failure:
        raise RuntimeError(failure+'; saved metrics: '+str(destination/'runtime-metrics.json'))
    if worker is not None and (len(served) != len(source_rows) or len(latencies) != len(source_rows)-1):
        raise ValueError('not all lighting generations reached the moving encoder; saved metrics: '+str(destination/'runtime-metrics.json'))
    streams = json.loads(subprocess.check_output(['/usr/bin/ffprobe', '-v', 'error', '-count_frames',
        '-show_entries', 'stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,sample_rate,channels',
        '-of', 'json', str(output)], timeout=30))['streams']
    video = next(row for row in streams if row['codec_type'] == 'video')
    if (video['codec_name'], video['width'], video['height'], video['avg_frame_rate'], video['nb_read_frames']) != ('h264', 1920, 1080, '20/1', '320'):
        raise ValueError('decoded video contract failed')
    result['decoded_streams'] = streams
    result['complete_cycle'] = full_cycle and written_phases == list(range(320))
    qualification.save_exact(destination/'runtime-proof.json', (json.dumps(result, indent=2)+'\n').encode())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('motion', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('captures', nargs='+', type=Path)
    parser.add_argument('--media', type=Path)
    parser.add_argument('--lighting-changes', action='store_true')
    parser.add_argument('--reference-only', action='store_true')
    parser.add_argument('--full-cycle', action='store_true', help='Encode all320 phases after exact-plan reference completion')
    parser.add_argument('--reference-progress', type=Path, help='Exact-plan phase receipts; resume this directory after a bounded yield')
    parser.add_argument('--scene-bundle', type=Path,
                        help='Exact saved candidate; defaults to the frozen served bundle')
    parser.add_argument('--reference-backend',choices=('python','rust'),default='python')
    parser.add_argument('--native',type=Path,help='Absolute native binary for Rust reference-only checks')
    args = parser.parse_args()
    if not args.reference_only and args.media is None:
        parser.error('--media is required for an encoding trial')
    if args.full_cycle and (args.reference_only or args.reference_progress is None):
        parser.error('--full-cycle requires completed --reference-progress, without --reference-only')
    if args.reference_progress is not None and not (args.reference_only or args.full_cycle):
        parser.error('--reference-progress requires --reference-only or --full-cycle')
    def deadline(signum, frame):
        raise TimeoutError('finite motion runtime diagnostic exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(args.motion, args.reference, args.captures, args.media, args.lighting_changes,
                              args.reference_only, args.reference_progress, full_cycle=args.full_cycle,
                              scene_bundle=args.scene_bundle,reference_backend=args.reference_backend,
                              native_executable=args.native), separators=(',', ':')))
    finally:
        signal.alarm(0)
