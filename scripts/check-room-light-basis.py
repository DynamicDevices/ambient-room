#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Measure scene-linear light/RGB factorization against actual full captures.

This is a finite architecture diagnostic, not qualification of arbitrary scene
states. Report errors rather than inventing acceptance thresholds or clipping
them away. Input files are original model-only synthetic fixtures.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / 'guest'))
from room_compositor import display_rgb


def main(directory):
    manifest = json.loads((directory / 'capture.json').read_text())
    if manifest.get('complete') is not True:
        raise ValueError('incomplete lighting capture, not a basis proof')
    if (manifest.get('schema'), manifest.get('synthetic_fixture'), manifest.get('width'),
            manifest.get('height')) != (1, True, 1920, 1080):
        raise ValueError('synthetic production-resolution lighting capture required')
    exposure = manifest['exposure']
    checksums = {row['file']: row['sha256'] for row in manifest['files']}
    expected_names = {f'lights-{index}.rgba16' for index in range(16)} | {f'color-{index}.rgba16' for index in range(10)}
    if len(checksums) != len(manifest['files']) or set(checksums) != expected_names:
        raise ValueError('exact complete light/RGB file set required')

    def frame(name):
        path = directory / name
        if path.stat().st_size != 1920 * 1080 * 4 * 2:
            raise ValueError('wrong production capture size')
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksums[name]:
            raise ValueError('lighting capture digest mismatch')
        pixels = np.memmap(path, dtype='<f2', mode='r', shape=(1080, 1920, 4))
        value = pixels[:, :, :3].astype(np.float32)
        if not np.isfinite(value).all() or (value < 0).any():
            raise ValueError('finite nonnegative source required')
        return value

    def compare(predicted, actual):
        negative = predicted < 0
        # Negative predictions are reported explicitly before display-domain
        # comparison; clipping here is diagnostic only, never hidden acceptance.
        rgb = display_rgb(np.maximum(predicted, 0), exposure).astype(np.int16)
        reference = display_rgb(actual, exposure).astype(np.int16)
        delta = np.abs(rgb - reference)
        return {'linear_max_error': float(np.abs(predicted - actual).max()),
                'display_max_error': int(delta.max()),
                'pixels_over_1': int((delta > 1).any(axis=2).sum()),
                'pixels_over_2': int((delta > 2).any(axis=2).sum()),
                'negative_predicted_channels': int(negative.sum()),
                'minimum_predicted_linear': float(predicted.min())}

    base = frame('lights-0.rgba16')
    basis = [frame(f'lights-{1 << bit}.rgba16') - base for bit in range(4)]
    lights = []
    for mask in range(16):
        predicted = base.copy()
        for bit, field in enumerate(basis):
            if mask & (1 << bit):
                predicted += field
        lights.append({'mask': mask, **compare(predicted, frame(f'lights-{mask}.rgba16'))})
    # Material albedo and a light can share the input colour. Allow a quadratic
    # term for that product instead of assuming every RGB response is linear.
    black = frame('color-0.rgba16')
    srgb_mid = 128 / 255
    mid = ((srgb_mid + .055) / 1.055) ** 2.4
    linear, quadratic = [], []
    for channel in range(3):
        endpoint = frame(f'color-{channel + 1}.rgba16') - black
        middle = frame(f'color-{channel + 4}.rgba16') - black
        second = (middle - endpoint * mid) / (mid * mid - mid)
        quadratic.append(second)
        linear.append(endpoint - second)
    colors = []
    for index in (7, 8, 9):
        color = manifest['colors'][index]
        predicted = black.copy()
        for channel in range(3):
            srgb = int(color[1 + channel * 2:3 + channel * 2], 16) / 255
            value = srgb / 12.92 if srgb <= .04045 else ((srgb + .055) / 1.055) ** 2.4
            predicted += linear[channel] * value + quadratic[channel] * value * value
        colors.append({'color': color, **compare(predicted, frame(f'color-{index}.rgba16'))})
    result = {'synthetic_fixture': True, 'live_acceptance': False,
              'scene_sha256': manifest['scene_sha256'], 'seconds': manifest['seconds'],
              'scope': 'one fixed full-scene pose/context; all16 lamp combinations and3 held-out RGB colours',
              'lights': lights, 'rgb_quadratic': colors}
    (directory / 'basis-errors.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'evidence': str(directory / 'basis-errors.json'),
                      'lights_max_display_error': max(row['display_max_error'] for row in lights),
                      'lights_max_pixels_over_1': max(row['pixels_over_1'] for row in lights),
                      'lights_max_pixels_over_2': max(row['pixels_over_2'] for row in lights),
                      'rgb': colors}, separators=(',', ':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture_directory', type=Path)
    main(parser.parse_args().capture_directory.resolve())
