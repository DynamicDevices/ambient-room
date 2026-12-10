# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Selective exact-block frozen-pose lighting. No moving/live qualification.

Only changed response weights are decoded. Double-precision accumulation avoids
float32 update drift; a negative incremental result triggers a stateless rebuild,
not hidden clipping. Failed transitions cannot poison the committed frame/cache.
"""
import ctypes
from dataclasses import dataclass
import math
import os
from pathlib import Path
import stat

import numpy as np

from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_compositor import display_rgb
from room_light_response import response_weights
from room_lz4 import decompress_into


@dataclass(frozen=True)
class ReferenceLighting:
    response_manifest_sha256: str
    scene_sha256: str
    geometry_sha256: str
    exposure: float
    weights: bytes
    linear: np.ndarray
    image: np.ndarray


class IncrementalLightResponse:
    codec = 'lz4-block'

    def __init__(self, path, *, expected_geometry, expected_scene, expected_seconds,
                 max_asset_bytes, expected_size=(1920, 1080), allow_fixture=False):
        if (not _digest(expected_geometry) or not _digest(expected_scene)
                or type(expected_seconds) not in (int, float) or not math.isfinite(expected_seconds) or expected_seconds < 0
                or type(max_asset_bytes) is not int or max_asset_bytes <= 0 or type(allow_fixture) is not bool):
            raise ValueError('exact source/geometry/pose and payload allowance required')
        path = Path(path)
        if path.parent.is_symlink():
            raise ValueError('directory symlink refused')
        self.directory = path.parent.resolve(strict=True)
        payload = _read(self.directory/path.name, max_asset_bytes)
        manifest = _json(payload)
        self.manifest_sha256 = _sha(payload)
        _fields(manifest, 'schema kind synthetic_fixture geometry_sha256 scene_sha256 seconds width height exposure codec parent_response_sha256 planes')
        self.kind = manifest['kind']
        if (type(manifest['schema']) is not int or manifest['schema'] != 5
                or manifest['kind'] != 'ambient-room-frozen-pose-incremental-light-response'
                or type(manifest['synthetic_fixture']) is not bool or manifest['synthetic_fixture'] and not allow_fixture
                or manifest['geometry_sha256'] != expected_geometry or manifest['scene_sha256'] != expected_scene
                or type(manifest['seconds']) not in (int, float) or manifest['seconds'] != expected_seconds
                or manifest['codec'] != 'lz4-block' or not _digest(manifest['parent_response_sha256'])):
            raise ValueError('fixture, context, codec or frozen-pose mismatch')
        self.width, self.height, self.exposure = (manifest[key] for key in ('width', 'height', 'exposure'))
        if (any(type(value) is not int for value in (self.width, self.height))
                or not 0 < self.width <= 1920 or not 0 < self.height <= 1080 or expected_size != (self.width, self.height)
                or type(self.exposure) not in (int, float) or not math.isfinite(self.exposure)
                or not 0 < self.exposure < np.finfo(np.float32).max/65504
                or type(manifest['planes']) is not list or len(manifest['planes']) != 28):
            raise ValueError('bounded exact28-plane geometry required')
        self.geometry_sha256, self.scene_sha256 = expected_geometry, expected_scene
        self.synthetic_fixture, self.seconds = manifest['synthetic_fixture'], expected_seconds
        self._planes, max_raw, max_compressed = [], 0, 0
        for index, plane in enumerate(manifest['planes']):
            _fields(plane, 'index file bytes blocks')
            if (type(plane['index']) is not int or plane['index'] != index or plane['file'] != f'plane-{index}.lz4'
                    or type(plane['bytes']) is not int or plane['bytes'] <= 0
                    or type(plane['blocks']) is not list or len(plane['blocks']) != math.ceil(self.height/32)):
                raise ValueError('ordered exact plane files required')
            offset, y = 0, 0
            for block in plane['blocks']:
                _fields(block, 'offset compressed_bytes raw_bytes sha256 y height')
                if (any(type(block[key]) is not int for key in ('offset', 'compressed_bytes', 'raw_bytes', 'y', 'height'))
                        or block['offset'] != offset or block['y'] != y or block['height'] != min(32, self.height-y)
                        or block['raw_bytes'] != block['height']*self.width*3*4
                        or not 0 < block['compressed_bytes'] <= block['raw_bytes']+block['raw_bytes']//255+16
                        or not _digest(block['sha256'])):
                    raise ValueError('contiguous exact bounded LZ4 blocks required')
                max_raw, max_compressed = max(max_raw, block['raw_bytes']), max(max_compressed, block['compressed_bytes'])
                offset += block['compressed_bytes']
                y += block['height']
            if offset != plane['bytes'] or y != self.height:
                raise ValueError('plane length/coverage mismatch')
            self._planes.append(plane)
        # Two full float64 accumulators, old/new display ownership, native
        # workspace, float64 scratch and float32 display strip. Caller payload
        # accounting is not aggregate Python/encoder cgroup memory acceptance.
        peak = len(payload)+self.width*self.height*3*(8*2+3)+max_raw*4+max_compressed*2+1
        if peak > max_asset_bytes:
            raise ValueError('response exceeds caller payload allowance')
        self.payload_peak_bytes = peak
        self._workspace = ctypes.create_string_buffer(max_raw+1)
        self._weights = np.zeros(28, dtype=np.float64)
        self._linear = self._output = None
        self.stats = dict(transitions=0, planes_read=0, blocks_read=0, rebases=0, absolute_builds=0, incremental_builds=0)

    def _add(self, target, weights):
        for index in np.flatnonzero(weights):
            plane = self._planes[index]
            try:
                with os.fdopen(os.open(self.directory/plane['file'], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_size != plane['bytes']:
                        raise ValueError('exact regular plane file required')
                    self.stats['planes_read'] += 1
                    for block in plane['blocks']:
                        data = stream.read(block['compressed_bytes'])
                        if len(data) != block['compressed_bytes'] or _sha(data) != block['sha256']:
                            raise ValueError('decoded block digest/length changed')
                        raw = decompress_into(data, self._workspace, block['raw_bytes'])
                        values = np.frombuffer(raw, dtype='<f4').reshape(block['height'], self.width, 3)
                        if not np.isfinite(values).all():
                            raise ValueError('finite signed coefficients required')
                        scratch = np.multiply(values, weights[index], dtype=np.float64)
                        target[block['y']:block['y']+block['height']] += scratch
                        self.stats['blocks_read'] += 1
                        del values, raw, scratch, data
            except OSError as error:
                raise ValueError('missing or unsafe response plane') from error

    def render(self, mask, color):
        weights = response_weights(mask, color).astype(np.float64)
        if self._linear is not None and np.array_equal(weights, self._weights):
            return self._output
        delta = weights-self._weights
        absolute = self._linear is None or np.count_nonzero(weights) < np.count_nonzero(delta)
        candidate = (np.zeros((self.height, self.width, 3), dtype=np.float64)
                     if absolute else self._linear.copy())
        self._add(candidate, weights if absolute else delta)
        if (candidate < 0).any():
            # Rebase from immutable coefficients to distinguish accumulated
            # arithmetic error from a genuinely invalid fitted response.
            candidate.fill(0)
            self._add(candidate, weights)
            self.stats['rebases'] += 1
        if not np.isfinite(candidate).all() or (candidate < 0).any() or (candidate > np.finfo(np.float32).max).any():
            raise ValueError('nonfinite/negative/unrepresentable response; no clipping')
        output = np.empty((self.height, self.width, 3), dtype=np.uint8)
        for y in range(0, self.height, 32):
            output[y:y+32] = display_rgb(candidate[y:y+32].astype(np.float32), self.exposure)
        immutable = np.frombuffer(output.tobytes(), dtype=np.uint8).reshape(output.shape)
        # A committed accumulator is never mutated again. Read-only buffer
        # export lets another thread retain it without a second full-frame copy.
        # Future transitions always allocate/copy a separate candidate.
        candidate.setflags(write=False)
        committed = np.frombuffer(memoryview(candidate).toreadonly(), dtype=np.float64).reshape(candidate.shape)
        # Commit only after every block and display pixel has been validated.
        self._linear, self._weights, self._output = committed, weights, immutable
        self.stats['transitions'] += 1
        self.stats['absolute_builds' if absolute else 'incremental_builds'] += 1
        return self._output

    def snapshot(self):
        """Owner-thread hand-off of this exact committed, nonmutated buffer."""
        if self._linear is None:
            raise RuntimeError('lighting has not been prepared')
        return ReferenceLighting(self.manifest_sha256, self.scene_sha256, self.geometry_sha256,
                                 self.exposure, self._weights.tobytes(), self._linear, self._output)
