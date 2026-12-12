#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite fixed-cohort core comparison, using hash-checked saved room captures.

Not a whole-room, encoder/audio, container-limit or production qualification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / 'guest'))
from room_compositor import LinearSparseCompositor, RadiancePatch
from room_native_compositor import NativeCompositor


def load_capture(directory):
    manifest_path = directory / 'capture.json'
    manifest = json.loads(manifest_path.read_text())
    if not manifest['complete'] or manifest['schema'] != 1:
        raise ValueError('complete saved capture required')
    width, height = manifest['width'], manifest['height']
    if (width, height) != (1920, 1080):
        raise ValueError('production-size saved capture required')

    def frame(index):
        entry = next(row for row in manifest['completed'] if row['index'] == index)
        name = f'frame-{index}.rgba16'
        if entry['file'] != name:
            raise ValueError('unexpected saved capture filename')
        data = (directory / name).read_bytes()
        if len(data) != width * height * 8 or hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise ValueError('capture size or digest mismatch')
        return np.frombuffer(data, dtype='<f2').reshape(height, width, 4)[..., :3].astype(np.float32)

    base, changed = frame(0), frame(1)
    if [row['id'] for row in manifest['rows'][:2]] != ['base', 'lamp-0']:
        raise ValueError('expected saved base and tall-lamp capture')
    return base, changed, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--frames', type=int, default=20)
    args = parser.parse_args()
    if not 2 <= args.frames <= 400:
        parser.error('finite frame count must be between 2 and 400')
    base, changed, manifest = load_capture(args.capture)
    width, height = manifest['width'], manifest['height']
    python = LinearSparseCompositor(base, manifest['exposure'])
    delta = (changed - base)[None]
    patch = RadiancePatch(delta, 0, 0, python.background_sha256)
    max_error, different, python_seconds, rust_seconds = 0, 0, 0., 0.
    with NativeCompositor(args.native, base, manifest['exposure']) as native:
        for index in range(args.frames):
            layers = [patch] if index % 2 else []
            started = time.perf_counter()
            expected = python.render(layers, index / 20)
            python_seconds += time.perf_counter() - started
            started = time.perf_counter()
            actual = native.render(layers, index / 20)
            rust_seconds += time.perf_counter() - started
            errors = np.abs(actual.astype(np.int16) - expected.astype(np.int16))
            max_error = max(max_error, int(errors.max()))
            different += int(np.count_nonzero(errors))
    report = dict(kind='fixed-cohort-core-only', source=manifest['scene_sha256'],
                  capture_sha256=hashlib.sha256((args.capture / 'capture.json').read_bytes()).hexdigest(),
                  native_sha256=hashlib.sha256(args.native.read_bytes()).hexdigest(),
                  synthetic_state_fixture=manifest['synthetic_fixture'], frames=args.frames,
                  width=width, height=height, max_byte_error=max_error,
                  different_channel_samples=different, python_render_seconds=python_seconds,
                  rust_pipe_render_seconds=rust_seconds,
                  limits_qualified=False, encoder_audio_tested=False)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    if max_error:
        raise SystemExit('pixel equivalence failed; not qualified')


if __name__ == '__main__':
    main()
