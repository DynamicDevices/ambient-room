#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite joint lamp/RGB polynomial diagnostic, not a production light atlas.

Fit known-colour terms B + lamp + RGB + RGB² + lamp×RGB, and a distinct neutral
unknown-colour basis. Compare held-out actual full-scene captures in strips.
Report errors without inventing acceptance thresholds or hiding negative light.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _fields, _json, _read
from room_compositor import display_rgb


def sha(data):
    return hashlib.sha256(data).hexdigest()


def linear_color(color):
    if type(color) is not str or re.fullmatch('#[0-9a-fA-F]{6}', color) is None:
        raise ValueError('known RGB hex required')
    srgb = np.array([int(color[index:index+2], 16)/255 for index in (1, 3, 5)], dtype=np.float32)
    return np.where(srgb <= .04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)


def predict(samples, mask, color):
    if type(mask) is not int or not 0 <= mask < 16:
        raise ValueError('four-lamp integer mask required')
    if color == 'unknown':
        base = samples['unknown-base']
        result = base.copy()
        for lamp in range(4):
            if mask & (1 << lamp):
                result += samples[f'unknown-lamp-{lamp}']-base
        return result
    colors = linear_color(color)
    base = samples['base']
    lamps = [samples[f'lamp-{lamp}']-base for lamp in range(4)]
    result = base.copy()
    for lamp in range(4):
        if mask & (1 << lamp):
            result += lamps[lamp]
    middle = linear_color('#800000')[0]
    for rgb, amount in enumerate(colors):
        endpoint = samples[f'full-{rgb}']-base
        half = samples[f'half-{rgb}']-base
        quadratic = (half-endpoint*middle)/(middle*middle-middle)
        linear = endpoint-quadratic
        result += amount*linear+amount*amount*quadratic
        for lamp in range(4):
            if mask & (1 << lamp):
                cross = samples[f'cross-{lamp}-{rgb}']-base-lamps[lamp]-endpoint
                result += amount*cross
    return result


def verify_scene_bundle(expected, scene_bundle=None):
    """Verify actual bundle bytes, never accept a caller's bare digest claim."""
    if type(expected) is not str or re.fullmatch('[0-9a-f]{64}', expected) is None:
        raise ValueError('exact scene SHA256 required')
    path = (Path(__file__).resolve().parents[1]/'public/room3d.bundle.js'
            if scene_bundle is None else Path(scene_bundle))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('regular scene bundle required')
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(65536), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError('capture no longer matches selected source bundle')


def read_capture(directory, *, verify_files=True, scene_bundle=None):
    if type(verify_files) is not bool:
        raise ValueError('explicit file-verification mode required')
    if directory.is_symlink():
        raise ValueError('directory symlink refused')
    directory = directory.resolve(strict=True)
    manifest = _json(_read(directory/'capture.json', 1024*1024))
    _fields(manifest, 'schema kind synthetic_fixture complete case scene_sha256 graphics width height exposure strip_rows active seconds rows completed')
    if (manifest['schema'] != 1 or manifest['kind'] != 'ambient-room-joint-light-proof'
            or manifest['synthetic_fixture'] is not True or manifest['complete'] is not True
            or manifest['case'] not in ('pets', 'race') or manifest['strip_rows'] != 32
            or (manifest['width'], manifest['height']) != (1920, 1080)
            or len(manifest['rows']) != 40 or len(manifest['completed']) != 40):
        raise ValueError('complete original full-resolution40-capture diagnostic required')
    verify_scene_bundle(manifest['scene_sha256'], scene_bundle)
    files = []
    ids = set()
    for index, (row, record) in enumerate(zip(manifest['rows'], manifest['completed'])):
        _fields(row, 'id mask color basis values')
        _fields(record, 'index file sha256 strips')
        if (type(record['index']) is not int or record['index'] != index
                or record['file'] != f'frame-{index}.rgba16' or len(record['strips']) != 34
                or type(row['id']) is not str or row['id'] in ids or type(row['basis']) is not bool):
            raise ValueError('unique exact ordered capture records required')
        ids.add(row['id'])
        if verify_files:
            data = _read(directory/record['file'], 1920*1080*4*2)
            if len(data) != 1920*1080*4*2 or sha(data) != record['sha256']:
                raise ValueError('full capture length/digest changed')
            # Decoding also hashes its exact source strip, not this earlier read.
            if [sha(data[offset:offset+32*1920*8]) for offset in range(0, len(data), 32*1920*8)] != record['strips']:
                raise ValueError('strip hashes do not bind the captured full file')
            del data
        files.append(directory/record['file'])
    heldouts = [row for row in manifest['rows'] if not row['basis']]
    if len(heldouts) != 12:
        raise ValueError('twelve independent held-out captures required')
    return manifest, files


def capture_strip(manifest, files, strip, y, basis_only=False):
    h = min(32, 1080-y)
    samples = {}
    for row, record, path in zip(manifest['rows'], manifest['completed'], files):
        if basis_only and not row['basis']:
            continue
        # Match the exact bytes decoded, not an earlier full-file read.
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != 1920*1080*8:
                raise ValueError('regular unchanged source required')
            stream.seek(y*1920*8)
            data = stream.read(h*1920*8)
        if sha(data) != record['strips'][strip]:
            raise ValueError('decoded source strip changed')
        rgba = np.frombuffer(data, dtype='<f2').reshape(h, 1920, 4)
        if not np.isfinite(rgba).all() or (rgba[:, :, :3] < 0).any() or not (rgba[:, :, 3] == 1).all():
            raise ValueError('finite nonnegative opaque reference required')
        samples[row['id']] = rgba[:, :, :3].astype(np.float32)
    return samples


def main(directory, *, scene_bundle=None):
    manifest, files = read_capture(directory, scene_bundle=scene_bundle)
    directory = directory.resolve(strict=True)
    heldouts = [row for row in manifest['rows'] if not row['basis']]
    results = {row['id']: {'mask': row['mask'], 'color': row['color'], 'linear_max_error': 0.,
                          'display_max_error': 0, 'pixels_over_1': 0, 'pixels_over_2': 0,
                          'negative_predicted_channels': 0, 'minimum_predicted_linear': float('inf')}
               for row in heldouts}
    for strip, y in enumerate(range(0, 1080, 32)):
        samples = capture_strip(manifest, files, strip, y)
        for row in heldouts:
            predicted, actual = predict(samples, row['mask'], row['color']), samples[row['id']]
            output = display_rgb(np.maximum(predicted, 0), manifest['exposure']).astype(np.int16)
            reference = display_rgb(actual, manifest['exposure']).astype(np.int16)
            delta = np.abs(output-reference)
            result = results[row['id']]
            result['linear_max_error'] = max(result['linear_max_error'], float(np.max(np.abs(predicted-actual))))
            result['display_max_error'] = max(result['display_max_error'], int(delta.max()))
            result['pixels_over_1'] += int((delta > 1).any(axis=2).sum())
            result['pixels_over_2'] += int((delta > 2).any(axis=2).sum())
            result['negative_predicted_channels'] += int((predicted < 0).sum())
            result['minimum_predicted_linear'] = min(result['minimum_predicted_linear'], float(predicted.min()))
    result = {'schema': 1, 'synthetic_fixture': True, 'case': manifest['case'],
              'scene_sha256': manifest['scene_sha256'], 'seconds': manifest['seconds'],
              'qualified_live_catalogue': False, 'parameterized_runtime': False,
              'capture_frames': 40, 'basis_frames': 28, 'heldouts': results,
              'max_display_error': max(row['display_max_error'] for row in results.values()),
              'pixels_over_1': sum(row['pixels_over_1'] for row in results.values()),
              'negative_predicted_channels': sum(row['negative_predicted_channels'] for row in results.values())}
    receipt = directory/'interaction-errors.json'
    payload = (json.dumps(result, indent=2)+'\n').encode()
    if receipt.exists() or receipt.is_symlink():
        if _read(receipt, len(payload)) != payload:
            raise ValueError('existing diagnostic differs; preserve it')
    else:
        with receipt.open('xb') as stream:
            stream.write(payload)
    return {key: value for key, value in result.items() if key != 'heldouts'} | {'receipt': str(receipt)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--scene-bundle', type=Path, help='Exact saved candidate; defaults to the frozen served bundle')
    arguments = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite joint-light proof exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(arguments.capture, scene_bundle=arguments.scene_bundle), separators=(',', ':')))
    finally:
        signal.alarm(0)
