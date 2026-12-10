#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Bounded frozen-pose lighting response. NOT a moving whole-room renderer.

No network/device access. Exact geometry/pose/source binding and default fixture
refusal prevent using diagnostic poses as a live animation catalogue.
"""
import copy
import ctypes
import math
from pathlib import Path
import re
import zlib

import numpy as np

from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_assets import state_key
from room_compositor import display_rgb, render_plan
from room_lz4 import decompress_into

LIGHT_CHANNELS = ('lights.tall', 'lights.small', 'lights.soldering', 'lights.ceiling')


def response_key(snapshot, now, wardrobe_pose=None):
    render_plan(snapshot, now)  # Validate the original before normalizing params.
    geometry = copy.deepcopy(snapshot)
    for row in geometry['records']:
        if row['channel'] in LIGHT_CHANNELS or row['channel'] == 'cheerlights.color':
            row['value'] = 'unknown'
    return state_key(geometry, now, wardrobe_pose)


def linear_color(color):
    if type(color) is not str or re.fullmatch('#[0-9a-fA-F]{6}', color) is None:
        raise ValueError('known RGB hex required')
    value = np.array([int(color[index:index+2], 16)/255 for index in (1, 3, 5)], dtype=np.float32)
    return np.where(value <= .04045, value/12.92, ((value+.055)/1.055)**2.4)


def response_weights(mask, color):
    if type(mask) is not int or not 0 <= mask < 16:
        raise ValueError('four-lamp integer mask required')
    weights = np.zeros(28, dtype=np.float32)
    if type(color) is str and color in ('unknown', 'unavailable'):
        weights[23] = 1
        for lamp in range(4):
            weights[24+lamp] = bool(mask & (1 << lamp))
    else:
        rgb = linear_color(color)
        weights[0], weights[5:8], weights[8:11] = 1, rgb, rgb*rgb
        for lamp in range(4):
            if mask & (1 << lamp):
                weights[1+lamp] = 1
                weights[11+lamp*3:14+lamp*3] = rgb
    return weights


def compile_response(samples):
    """28 float32 response planes for one already-validated spatial strip."""
    base = samples['base']
    lamps = [samples[f'lamp-{lamp}']-base for lamp in range(4)]
    endpoints = [samples[f'full-{rgb}']-base for rgb in range(3)]
    middle = linear_color('#800000')[0]
    square = [(samples[f'half-{rgb}']-base-endpoints[rgb]*middle)/(middle*middle-middle) for rgb in range(3)]
    linear = [endpoints[rgb]-square[rgb] for rgb in range(3)]
    crosses = [samples[f'cross-{lamp}-{rgb}']-base-lamps[lamp]-endpoints[rgb]
               for lamp in range(4) for rgb in range(3)]
    unknown = samples['unknown-base']
    return np.stack([base, *lamps, *linear, *square, *crosses, unknown,
                     *(samples[f'unknown-lamp-{lamp}']-unknown for lamp in range(4))]).astype('<f4', copy=False)


def evaluate_response(coefficients, weights):
    if (not isinstance(coefficients, np.ndarray) or coefficients.dtype != np.dtype('<f4')
            or coefficients.ndim != 4 or coefficients.shape[0] != 28 or coefficients.shape[-1] != 3
            or not isinstance(weights, np.ndarray) or weights.shape != (28,) or weights.dtype != np.float32):
        raise ValueError('typed28-plane response and weights required')
    result = np.zeros(coefficients.shape[1:], dtype=np.float32)
    scratch = np.empty_like(result)
    for index in np.flatnonzero(weights):
        np.multiply(coefficients[index], weights[index], out=scratch)
        result += scratch
    if not np.isfinite(result).all() or (result < 0).any():
        raise ValueError('nonfinite or negative predicted radiance; response unqualified')
    return result


class FrozenLightResponse:
    def __init__(self, path, *, expected_geometry, expected_scene, expected_seconds,
                 max_asset_bytes, expected_size=(1920, 1080), allow_fixture=False):
        if (not _digest(expected_geometry) or not _digest(expected_scene)
                or type(expected_seconds) not in (int, float) or not math.isfinite(expected_seconds) or expected_seconds < 0
                or type(max_asset_bytes) is not int or max_asset_bytes <= 0 or type(allow_fixture) is not bool):
            raise ValueError('exact source/geometry/pose and asset allowance required')
        path = Path(path)
        if path.parent.is_symlink():
            raise ValueError('symlink directory refused')
        self.directory = path.parent.resolve(strict=True)
        metadata = _read(self.directory/path.name, max_asset_bytes)
        manifest = _json(metadata)
        if type(manifest) is not dict:
            raise ValueError('typed response manifest required')
        self.manifest_sha256 = _sha(metadata)
        self.kind = manifest.get('kind')
        fields = 'schema kind synthetic_fixture geometry_sha256 scene_sha256 seconds width height exposure strips'
        _fields(manifest, fields+(' codec' if 'codec' in manifest else ''))
        self.codec = manifest.get('codec', 'zlib')
        if self.codec not in ('zlib', 'lz4-block'):
            raise ValueError('reviewed bounded response codec required')
        if (type(manifest['schema']) is not int or manifest['schema'] != 4
                or manifest['kind'] != 'ambient-room-frozen-pose-light-response'
                or type(manifest['synthetic_fixture']) is not bool or manifest['synthetic_fixture'] and not allow_fixture
                or manifest['geometry_sha256'] != expected_geometry or manifest['scene_sha256'] != expected_scene
                or type(manifest['seconds']) not in (int, float) or manifest['seconds'] != expected_seconds):
            raise ValueError('fixture, source, geometry or frozen-pose mismatch')
        self.width, self.height, self.exposure = (manifest[key] for key in ('width', 'height', 'exposure'))
        if (any(type(value) is not int for value in (self.width, self.height))
                or (self.width, self.height) != expected_size or not 0 < self.width <= 1920 or not 0 < self.height <= 1080
                or type(self.exposure) not in (int, float) or not math.isfinite(self.exposure) or not 0 < self.exposure < np.finfo(np.float32).max/65504
                or type(manifest['strips']) is not list or not manifest['strips']):
            raise ValueError('bounded output and strips required')
        self.synthetic_fixture = manifest['synthetic_fixture']
        self.geometry_sha256, self.scene_sha256 = expected_geometry, expected_scene
        self.seconds, self.strips = expected_seconds, []
        y, names = 0, {path.name}
        suffix = 'lz4' if self.codec == 'lz4-block' else 'zlib'
        for row in manifest['strips']:
            _fields(row, 'file sha256 y height raw_bytes compressed_bytes')
            if (any(type(row[key]) is not int for key in ('y', 'height', 'raw_bytes', 'compressed_bytes'))
                    or row['y'] != y or not 0 < row['height'] <= self.height-y
                    or type(row['file']) is not str or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*\.'+suffix, row['file']) is None
                    or row['file'] in names or not _digest(row['sha256']) or row['compressed_bytes'] <= 0
                    or row['raw_bytes'] != 28*row['height']*self.width*3*4):
                raise ValueError('contiguous typed unique strip records required')
            # Payload allowance includes concurrent compressed/raw buffers,
            # linear strip scratch and old/new immutable display output. It
            # is not an aggregate process/cgroup memory guarantee.
            peak = (len(metadata)+3*self.width*self.height*3+2*row['raw_bytes']
                    +2*row['compressed_bytes']+2*row['height']*self.width*3*4)
            if peak > max_asset_bytes:
                raise ValueError('strip exceeds caller payload allowance')
            names.add(row['file'])
            self.strips.append(dict(row))
            y += row['height']
        if y != self.height:
            raise ValueError('strips do not cover the full output')
        self._parameters, self._output = None, None
        self._workspace = None

    def render(self, mask, color):
        weights = response_weights(mask, color)
        parameters = weights.tobytes()
        if self._parameters == parameters:
            return self._output
        output = np.empty((self.height, self.width, 3), dtype=np.uint8)
        for row in self.strips:
            coefficients = self._decode(row)
            linear = evaluate_response(coefficients, weights)
            output[row['y']:row['y']+row['height']] = display_rgb(linear, self.exposure)
            del coefficients, linear
        # A failed transition never relabels the prior output as the new state.
        self._output = np.frombuffer(output.tobytes(), dtype=np.uint8).reshape(output.shape)
        self._parameters = parameters
        return self._output

    def _decode(self, row):
        """Private transient coefficient view, consumed before next decode."""
        compressed = _read(self.directory/row['file'], row['compressed_bytes'])
        if len(compressed) != row['compressed_bytes'] or _sha(compressed) != row['sha256']:
            raise ValueError('response strip digest/length changed')
        if self.codec == 'lz4-block':
            if self._workspace is None:
                self._workspace = ctypes.create_string_buffer(max(item['raw_bytes'] for item in self.strips)+1)
            raw = decompress_into(compressed, self._workspace, row['raw_bytes'])
        else:
            try:
                decoder = zlib.decompressobj()
                raw = decoder.decompress(compressed, row['raw_bytes']+1)
            except zlib.error as error:
                raise ValueError('invalid compressed response') from error
            if len(raw) != row['raw_bytes'] or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError('wrong bounded response stream')
        coefficients = np.frombuffer(raw, dtype='<f4').reshape(28, row['height'], self.width, 3)
        if not np.isfinite(coefficients).all():
            raise ValueError('finite response coefficients required')
        return coefficients


def load_light_response(path, **options):
    manifest = _json(_read(Path(path), options['max_asset_bytes']))
    if type(manifest) is not dict:
        raise ValueError('typed response manifest required')
    if manifest.get('kind') == 'ambient-room-frozen-pose-light-response':
        return FrozenLightResponse(path, **options)
    if manifest.get('kind') == 'ambient-room-frozen-pose-incremental-light-response':
        from room_light_incremental import IncrementalLightResponse
        return IncrementalLightResponse(path, **options)
    raise ValueError('reviewed frozen-pose response kind required')
