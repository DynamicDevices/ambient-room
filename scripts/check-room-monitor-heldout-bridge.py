#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Compare saved printing-room and music-monitor heldouts at one exact pose.

No graphics capture or runtime context admission. Twelve heldouts do not prove
all room combinations, all artwork, or a continuous cycle.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import signal

import numpy as np


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bridge = load('heldout_bridge', 'check-room-monitor-context-bridge.py')
monitor = load('heldout_monitor', 'check-room-monitor-light-response.py')
reader = bridge.reader
FRAME_BYTES = 1920 * 1080 * 8


def row_values(values, mask, color):
    return [{**value, 'value': 'on' if mask & (1 << monitor.LIGHTS.index(value['channel'])) else 'off'}
            if value['channel'] in monitor.LIGHTS else {**value, 'value': color}
            if value['channel'] == 'cheerlights.color' else value for value in values]


def validate_pair(printing, music, phase):
    if type(phase) is not int or not 0 <= phase < 320:
        raise ValueError('exact integer phase within the320-pose cycle required')
    if (type(music.get('schema')) is not int or music['schema'] != 1
            or music.get('kind') != 'ambient-room-monitor-light-response-capture'
            or music.get('synthetic_fixture') is not True or music.get('complete') is not True
            or type(music.get('seconds')) not in (int, float) or music['seconds'] != phase / 20
            or printing['seconds'] != phase / 20 or printing['exposure'] != 1.05
            or printing['scene_sha256'] != music.get('scene_sha256')
            or printing['graphics'] != music.get('graphics')
            or printing['case'] != 'pets'):
        raise ValueError('exact completed source/backend/pose and original display transform required')
    # Validate all18 channels before applying the four-lamp/colour case values.
    bridge.normalized_values(printing['active'], 'printing')
    bridge.normalized_values(music['values'], 'music')
    if row_values(music['values'], 0, '#000000') != music['values']:
        raise ValueError('original monitor baseline must have all lights off and black RGB')
    contract = monitor.sample_contract()
    if len(printing['rows']) != 40 or type(music.get('rows')) is not list or len(music['rows']) != 40:
        raise ValueError('all forty original ordered capture cases required')
    for left, right, expected in zip(printing['rows'], music['rows'], contract):
        for row in (left, right):
            if (type(row.get('mask')) is not int or type(row.get('basis')) is not bool
                    or tuple(row.get(key) for key in ('id', 'mask', 'color', 'basis')) != expected):
                raise ValueError('exact ordered independent capture cases required')
        wanted = row_values(music['values'], right['mask'], right['color'])
        if (left['values'] != row_values(printing['active'], left['mask'], left['color'])
                or bridge.normalized_values(left['values'], 'printing')
                != bridge.normalized_values(wanted, 'music')):
            raise ValueError('only the explicitly compared monitor preset may differ')
    return [(index, row) for index, row in enumerate(music['rows']) if not row['basis']]


def linear_rgba(raw):
    rgba = np.frombuffer(raw, dtype='<f2').reshape(1080, 1920, 4)
    if not np.isfinite(rgba).all() or (rgba[:, :, :3] < 0).any() or not (rgba[:, :, 3] == 1).all():
        raise ValueError('finite nonnegative opaque full-scene reference required')
    return rgba


def compare(printing_path, music_path, source, phase, output):
    printing_path, music_path, source, output = map(Path, (printing_path, music_path, source, output))
    if music_path.is_symlink():
        raise ValueError('monitor directory symlink refused')
    music_path = music_path.resolve(strict=True)
    left_raw = bridge._read(printing_path / 'capture.json', 1024 * 1024)
    right_raw = bridge._read(music_path / 'capture.json', 64 * 1024)
    printing, files = reader.read_capture(printing_path, verify_files=False, scene_bundle=source)
    if printing != bridge._json(left_raw):
        raise ValueError('printing metadata changed at comparison startup')
    music = bridge._json(right_raw)
    pairs = validate_pair(printing, music, phase)
    reader.verify_scene_bundle(music['scene_sha256'], music_path / 'room3d.bundle.js')
    reader.verify_scene_bundle(music['player_source_sha256'], music_path / 'room-player-display.js')
    artwork = monitor.file_bytes(music_path, music['source_owned_rgba'], 640 * 360 * 4)
    results = []
    for index, row in pairs:
        record = printing['completed'][index]
        before_raw = bridge._read(files[index], FRAME_BYTES)
        if len(before_raw) != FRAME_BYTES or bridge._sha(before_raw) != record['sha256']:
            raise ValueError('printing full-scene reference changed')
        if [bridge._sha(before_raw[offset:offset + 32 * 1920 * 8])
                for offset in range(0, FRAME_BYTES, 32 * 1920 * 8)] != record['strips']:
            raise ValueError('printing strips no longer bind the decoded reference')
        after_raw = monitor.file_bytes(music_path, row['spherical'], FRAME_BYTES)
        before, after = linear_rgba(before_raw), linear_rgba(after_raw)
        result = dict(id=row['id'], mask=row['mask'], color=row['color'],
                      printing_sha256=record['sha256'], music_sha256=row['spherical']['sha256'],
                      linear_changed_pixels=0, outside_linear_changed_pixels=0,
                      display_changed_pixels=0, outside_display_changed_pixels=0, max_display_change=0)
        for y in range(0, 1080, 32):
            part = bridge.compare_strip(before[y:y+32, :, :3].astype(np.float32),
                                        after[y:y+32, :, :3].astype(np.float32), y)
            for key in ('linear_changed_pixels', 'outside_linear_changed_pixels',
                        'display_changed_pixels', 'outside_display_changed_pixels'):
                result[key] += part[key]
            result['max_display_change'] = max(result['max_display_change'], part['max_display_change'])
        results.append(result)
    if (bridge._read(printing_path / 'capture.json', 1024 * 1024) != left_raw
            or bridge._read(music_path / 'capture.json', 64 * 1024) != right_raw):
        raise ValueError('capture metadata changed during comparison')
    reader.verify_scene_bundle(printing['scene_sha256'], source)
    reader.verify_scene_bundle(music['scene_sha256'], music_path / 'room3d.bundle.js')
    reader.verify_scene_bundle(music['player_source_sha256'], music_path / 'room-player-display.js')
    if monitor.file_bytes(music_path, music['source_owned_rgba'], 640 * 360 * 4) != artwork:
        raise ValueError('artwork changed during comparison')
    report = dict(schema=1, kind='ambient-room-monitor-heldout-context-comparison',
                  synthetic_fixture=True, phase_index=phase, seconds=phase/20,
                  scene_sha256=printing['scene_sha256'], graphics=printing['graphics'],
                  printing_capture_sha256=bridge._sha(left_raw), music_capture_sha256=bridge._sha(right_raw),
                  player_source_sha256=music['player_source_sha256'], artwork_sha256=bridge._sha(artwork),
                  implementation_sha256={str(Path(module.__file__).resolve()):
                      monitor.source_digest(Path(module.__file__)) for module in (bridge, monitor, reader)},
                  checker_sha256=monitor.source_digest(Path(__file__)), region=list(bridge.REGION),
                  comparisons=results,
                  monitor_content_changed=any(row['display_changed_pixels'] for row in results),
                  all_linear_changes_inside_region=all(row['outside_linear_changed_pixels'] == 0 for row in results),
                  all_display_changes_inside_region=all(row['outside_display_changed_pixels'] == 0 for row in results),
                  runtime_admission=False, continuous_cycle_qualified=False, live_acceptance=False,
                  credit='h/t Hans Scharler — CheerLights Live / Dial-Up Dusk')
    with output.open('x') as stream:
        json.dump(report, stream, indent=2)
    return dict(report=str(output), phase_index=phase, paired_cases=len(results),
                monitor_content_changed=report['monitor_content_changed'],
                outside_linear_changes=sum(row['outside_linear_changed_pixels'] for row in results),
                outside_display_changes=sum(row['outside_display_changed_pixels'] for row in results),
                runtime_admission=False, continuous_cycle_qualified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('printing', 'music', 'source', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--phase', required=True, type=int)
    args = parser.parse_args()
    def deadline(*_):
        raise TimeoutError('saved-reference comparison exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        result = compare(args.printing, args.music, args.source, args.phase, args.output)
        print(json.dumps(result), flush=True)
        if result['outside_linear_changes'] or result['outside_display_changes'] or not result['monitor_content_changed']:
            raise SystemExit(1)
    finally:
        signal.alarm(0)
