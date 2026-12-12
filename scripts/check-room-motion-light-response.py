#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Measure exact sparse coefficient changes between two captured motion phases.

Finite offline diagnostic, not a moving asset loader or live-room qualification.
No approximation threshold: retain every nonzero signed coefficient difference.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import signal
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _read, _sha
from room_compositor import display_rgb
from room_light_response import compile_response, evaluate_response, response_weights
from room_lz4 import compress_block, decompress_block

spec = importlib.util.spec_from_file_location('light_diagnostic', Path(__file__).with_name('check-room-light-interactions.py'))
diagnostic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostic)


def roundtrip_strip(before, after, emit=None):
    """Return exact reconstructed coefficients and actual cropped codec metrics."""
    if (not isinstance(before, np.ndarray) or not isinstance(after, np.ndarray)
            or before.dtype != np.dtype('<f4') or after.dtype != before.dtype
            or before.shape != after.shape or before.ndim != 4
            or before.shape[0] != 28 or before.shape[-1] != 3
            or not 0 < before.shape[1] <= 32 or not 0 < before.shape[2] <= 1920
            or not np.isfinite(before).all() or not np.isfinite(after).all()):
        raise ValueError('bounded finite matching28-plane float32 strips required')
    restored = before.astype(np.float64)
    metrics = dict(compressed_bytes=0, raw_bytes=0, changed_pixels=0, rectangle_pixels=0, blocks=0)
    for index in range(28):
        difference = after[index].astype(np.float64)-restored[index]
        ys, xs = np.nonzero(np.any(difference != 0, axis=2))
        if not len(xs):
            continue
        x0, x1, y0, y1 = int(xs.min()), int(xs.max())+1, int(ys.min()), int(ys.max())+1
        raw = difference[y0:y1, x0:x1].astype('<f8').tobytes()
        encoded = compress_block(raw)
        decoded = decompress_block(encoded, len(raw))
        if decoded != raw:
            raise ValueError('motion coefficient codec changed exact bytes')
        if emit is not None:
            emit(dict(plane=index, x=x0, y=y0, width=x1-x0, height=y1-y0,
                      raw_bytes=len(raw), compressed_bytes=len(encoded), sha256=_sha(encoded)), encoded)
        values = np.frombuffer(decoded, dtype='<f8').reshape(y1-y0, x1-x0, 3)
        restored[index, y0:y1, x0:x1] += values
        metrics['compressed_bytes'] += len(encoded)
        metrics['raw_bytes'] += len(raw)
        metrics['changed_pixels'] += len(xs)
        metrics['rectangle_pixels'] += (x1-x0)*(y1-y0)
        metrics['blocks'] += 1
    result = restored.astype('<f4')
    if not np.array_equal(result, after):
        raise ValueError('sparse motion did not restore exact coefficient values')
    return result, metrics


def main(before_path, after_path, *, scene_bundle=None):
    before_manifest, before_files = diagnostic.read_capture(before_path, scene_bundle=scene_bundle)
    after_manifest, after_files = diagnostic.read_capture(after_path, scene_bundle=scene_bundle)
    for key in ('case', 'scene_sha256', 'graphics', 'width', 'height', 'exposure', 'strip_rows', 'active', 'rows'):
        if before_manifest[key] != after_manifest[key]:
            raise ValueError('only motion phase may differ between captures: '+key)
    if before_manifest['seconds'] == after_manifest['seconds']:
        raise ValueError('two distinct phases required')
    heldouts = [row for row in after_manifest['rows'] if not row['basis']]
    totals = dict(compressed_bytes=0, raw_bytes=0, changed_pixels=0, rectangle_pixels=0, blocks=0)
    errors = {row['id']: dict(max_display_error=0, pixels_over_1=0) for row in heldouts}
    for strip, y in enumerate(range(0, 1080, 32)):
        before_samples = diagnostic.capture_strip(before_manifest, before_files, strip, y, basis_only=True)
        before = compile_response(before_samples)
        del before_samples
        after_samples = diagnostic.capture_strip(after_manifest, after_files, strip, y)
        after = compile_response(after_samples)
        restored, metrics = roundtrip_strip(before, after)
        for key in totals:
            totals[key] += metrics[key]
        for row in heldouts:
            predicted = evaluate_response(restored, response_weights(row['mask'], row['color']))
            delta = np.abs(display_rgb(predicted, after_manifest['exposure']).astype(np.int16)
                           - display_rgb(after_samples[row['id']], after_manifest['exposure']).astype(np.int16))
            error = errors[row['id']]
            error['max_display_error'] = max(error['max_display_error'], int(delta.max()))
            error['pixels_over_1'] += int(np.any(delta > 1, axis=2).sum())
        del before, after, restored, after_samples, predicted, delta
    result = dict(schema=1, synthetic_fixture=True, two_phase_diagnostic=True,
                  scene_sha256=before_manifest['scene_sha256'],
                  capture_sha256=[_sha(_read(path/'capture.json', 1024*1024)) for path in (before_path, after_path)],
                  seconds=[before_manifest['seconds'], after_manifest['seconds']],
                  exact_coefficient_reconstruction=True, zero_threshold=True, **totals, heldouts=errors,
                  max_display_error=max(row['max_display_error'] for row in errors.values()),
                  pixels_over_1=sum(row['pixels_over_1'] for row in errors.values()),
                  complete_cycle=False, parameterized_runtime=False, guest_resource_acceptance=False, live_acceptance=False)
    destination = Path(tempfile.mkdtemp(prefix='motion-light-diagnostic-', dir=after_path))
    with (destination/'proof.json').open('x') as stream:
        json.dump(result, stream, indent=2)
    return {**result, 'proof': str(destination/'proof.json')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--scene-bundle', type=Path,
                        help='Exact saved candidate; defaults to the frozen served bundle')
    arguments = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite motion-light diagnostic exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(arguments.before, arguments.after,
                              scene_bundle=arguments.scene_bundle), separators=(',', ':')))
    finally:
        signal.alarm(0)
