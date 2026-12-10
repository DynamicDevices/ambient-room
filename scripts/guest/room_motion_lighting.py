# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Source-bound sparse motion response. Partial fixtures are opt-in only.

Each phase is an absolute signed coefficient correction to one exact reference
pose, never an accumulating chain. No network, state discovery or sender here.
The writer owns motion decoding. Optional off-writer preparation publishes a
committed read-only reference snapshot; its accumulator is never mutated again.
"""
import ctypes
import math
import os
from pathlib import Path
import stat
import time

import numpy as np

from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_compositor import display_rgb
from room_light_incremental import IncrementalLightResponse, ReferenceLighting
from room_light_response import response_weights
from room_lz4 import decompress_into
from room_prepare import LightingSelection


class MotionLightResponse:
    def __init__(self, path, reference_path, *, expected_manifest_sha256,
                 expected_scene, expected_geometry, max_asset_bytes,
                 expected_size=(1920, 1080), allow_fixture=False):
        if (not all(_digest(value) for value in (expected_manifest_sha256, expected_scene, expected_geometry))
                or type(max_asset_bytes) is not int or max_asset_bytes <= 0
                or type(allow_fixture) is not bool or type(expected_size) is not tuple
                or len(expected_size) != 2 or any(type(value) is not int or value <= 0 for value in expected_size)):
            raise ValueError('exact motion/source/context and payload allowance required')
        path = Path(path)
        if path.parent.is_symlink():
            raise ValueError('directory symlink refused')
        self.directory = path.parent.resolve(strict=True)
        payload = _read(self.directory/path.name, min(max_asset_bytes, 1024*1024))
        if _sha(payload) != expected_manifest_sha256:
            raise ValueError('motion manifest changed')
        manifest = _json(payload)
        _fields(manifest, 'schema kind synthetic_fixture complete_cycle scene_sha256 geometry_sha256 reference_response_sha256 reference_seconds width height fps period phases')
        if (type(manifest['schema']) is not int or manifest['schema'] != 6
                or manifest['kind'] != 'ambient-room-motion-light-response'
                or type(manifest['synthetic_fixture']) is not bool
                or manifest['synthetic_fixture'] and not allow_fixture
                or type(manifest['complete_cycle']) is not bool
                or not manifest['complete_cycle'] and not (manifest['synthetic_fixture'] and allow_fixture)
                or manifest['scene_sha256'] != expected_scene or manifest['geometry_sha256'] != expected_geometry
                or not _digest(manifest['reference_response_sha256'])
                or type(manifest['reference_seconds']) not in (int, float)
                or not math.isfinite(manifest['reference_seconds']) or not 0 <= manifest['reference_seconds'] < 16
                or type(manifest['fps']) is not int or manifest['fps'] != 20
                or type(manifest['period']) is not int or manifest['period'] != 16
                or any(type(manifest[key]) is not int for key in ('width', 'height'))
                or (manifest['width'], manifest['height']) != expected_size
                or not 0 < manifest['width'] <= 1920 or not 0 < manifest['height'] <= 1080
                or type(manifest['phases']) is not list or not 0 < len(manifest['phases']) <= 320):
            raise ValueError('fixture, cycle, source or context mismatch')
        self.width, self.height = expected_size
        self.kind, self.manifest_sha256 = manifest['kind'], expected_manifest_sha256
        self.synthetic_fixture, self.complete_cycle = manifest['synthetic_fixture'], manifest['complete_cycle']
        self._phases, previous, max_metadata = {}, -1, 0
        for phase in manifest['phases']:
            _fields(phase, 'index seconds file bytes sha256')
            index = phase['index']
            if (type(index) is not int or not previous < index < 320
                    or type(phase['seconds']) not in (int, float) or phase['seconds'] != index/20
                    or phase['file'] != f'phase-{index}.json' or not _digest(phase['sha256'])
                    or type(phase['bytes']) is not int or not 0 < phase['bytes'] <= 1024*1024):
                raise ValueError('ordered bounded20Hz phases required')
            self._phases[index] = phase
            previous, max_metadata = index, max(max_metadata, phase['bytes'])
        if self.complete_cycle and list(self._phases) != list(range(320)):
            raise ValueError('complete cycle requires every20Hz phase')
        # Two display frames+conversion ownership, one native delta workspace,
        # band accumulator and arithmetic/transform scratch; metadata allowance.
        # Payload accounting is not a Python/encoder cgroup memory claim.
        max_raw = min(32, self.height)*self.width*3*8
        motion_peak = len(payload)+max_metadata*8+self.width*self.height*3*4+max_raw*8+1
        if motion_peak >= max_asset_bytes:
            raise ValueError('motion exceeds caller payload allowance')
        self._reference = IncrementalLightResponse(reference_path,
            expected_geometry=expected_geometry, expected_scene=expected_scene,
            expected_seconds=manifest['reference_seconds'], expected_size=expected_size,
            max_asset_bytes=max_asset_bytes-motion_peak, allow_fixture=allow_fixture)
        if (self._reference.manifest_sha256 != manifest['reference_response_sha256']
                or self._reference.synthetic_fixture != self.synthetic_fixture):
            raise ValueError('exact matching reference response required')
        self.payload_peak_bytes = motion_peak+self._reference.payload_peak_bytes
        self._max_asset_bytes = max_asset_bytes
        self._max_raw = max_raw
        self._workspace = ctypes.create_string_buffer(max_raw+1)
        self._key = self._output = None
        self._external_preparation = False
        self._validated_reference = None
        self.stats = dict(frames=0, blocks_read=0, bands_mapped=0, pixels_mapped=0)

    def detach_lighting_preparation(self):
        """Give exclusive reference-renderer ownership to one external worker."""
        if self._external_preparation:
            raise RuntimeError('reference preparation already detached')
        # A writer may retain the prior generation while the worker commits
        # another. Reference preparation already accounts its own two buffers.
        detached_peak = self.payload_peak_bytes+self.width*self.height*3*8
        if detached_peak > self._max_asset_bytes:
            raise ValueError('caller allowance must cover one retained lighting generation')
        self.payload_peak_bytes = detached_peak
        self._external_preparation = True
        return self._reference

    def render_selection(self, selection, index, *, clock=time.monotonic):
        if not callable(clock):
            raise ValueError('monotonic clock required')
        now = clock()
        if (type(selection) is not LightingSelection or type(now) not in (int, float) or not math.isfinite(now)
                or selection.failure is not None or selection.frame is None or selection.requested is None
                or type(selection.current) is not bool
                or selection.requested.valid_until <= now or selection.frame.request.valid_until <= now
                or selection.current != (selection.frame.request.version == selection.requested.version)
                or selection.frame.reference is None):
            raise ValueError('fresh valid lighting selection required')
        frame = selection.frame
        output = self.render(frame.request.mask, frame.request.color, index, prepared=frame.reference)
        finished = clock()
        if (type(finished) not in (int, float) or not math.isfinite(finished) or finished < now
                or selection.requested.valid_until <= finished or frame.request.valid_until <= finished):
            raise ValueError('lighting expired during motion composition')
        return output

    def _phase(self, index):
        if type(index) is not int or index not in self._phases:
            raise ValueError('captured phase required; no nearest-frame substitution')
        phase = self._phases[index]
        payload = _read(self.directory/phase['file'], phase['bytes'])
        if len(payload) != phase['bytes'] or _sha(payload) != phase['sha256']:
            raise ValueError('phase metadata changed')
        data = _json(payload)
        _fields(data, 'schema kind index seconds source_capture_sha256 payload_file payload_bytes blocks')
        if (type(data['schema']) is not int or data['schema'] != 1
                or data['kind'] != 'ambient-room-motion-light-phase'
                or type(data['index']) is not int or data['index'] != index
                or type(data['seconds']) not in (int, float) or data['seconds'] != phase['seconds']
                or not _digest(data['source_capture_sha256']) or data['payload_file'] != f'phase-{index}.lz4'
                or type(data['payload_bytes']) is not int or data['payload_bytes'] < 0
                or type(data['blocks']) is not list or len(data['blocks']) > 28*math.ceil(self.height/32)):
            raise ValueError('typed bounded phase required')
        offset, previous = 0, (-1, -1)
        for block in data['blocks']:
            _fields(block, 'plane band x y width height offset compressed_bytes raw_bytes sha256')
            if any(type(block[key]) is not int for key in ('plane', 'band', 'x', 'y', 'width', 'height', 'offset', 'compressed_bytes', 'raw_bytes')):
                raise ValueError('integer delta geometry required')
            key = block['band'], block['plane']
            raw_bytes = block['height']*block['width']*3*8
            if (not previous < key or not 0 <= block['plane'] < 28
                    or block['band'] % 32 or not 0 <= block['band'] < self.height
                    or not 0 <= block['x'] < self.width or not 0 < block['width'] <= self.width-block['x']
                    or not block['band'] <= block['y'] < min(block['band']+32, self.height)
                    or not 0 < block['height'] <= min(block['band']+32, self.height)-block['y']
                    or block['offset'] != offset or block['raw_bytes'] != raw_bytes
                    or raw_bytes > self._max_raw or not 0 < block['compressed_bytes'] <= raw_bytes+raw_bytes//255+16
                    or not _digest(block['sha256'])):
                raise ValueError('ordered disjoint-per-term bounded blocks required')
            offset += block['compressed_bytes']
            previous = key
        if offset != data['payload_bytes']:
            raise ValueError('exact phase payload coverage required')
        return data

    def render(self, mask, color, index, *, prepared=None):
        weights = response_weights(mask, color).astype(np.float64)
        if self._external_preparation != (prepared is not None):
            raise ValueError('exclusive prepared-reference mode required after detaching')
        if prepared is not None and prepared is not self._validated_reference:
            if (type(prepared) is not ReferenceLighting
                    or prepared.response_manifest_sha256 != self._reference.manifest_sha256
                    or prepared.scene_sha256 != self._reference.scene_sha256
                    or prepared.geometry_sha256 != self._reference.geometry_sha256
                    or prepared.exposure != self._reference.exposure
                    or not isinstance(prepared.linear, np.ndarray) or prepared.linear.dtype != np.float64
                    or prepared.linear.shape != (self.height, self.width, 3) or prepared.linear.flags.writeable
                    or not np.isfinite(prepared.linear).all() or (prepared.linear < 0).any()
                    or not isinstance(prepared.image, np.ndarray) or prepared.image.dtype != np.uint8
                    or prepared.image.shape != prepared.linear.shape or prepared.image.flags.writeable):
                raise ValueError('matching committed lighting snapshot required')
            self._validated_reference = prepared
        if prepared is not None and prepared.weights != weights.tobytes():
            raise ValueError('snapshot weights do not match requested lighting')
        key = weights.tobytes(), index
        # Validate even cached requests; bool must not alias an integer phase.
        if type(index) is not int or index not in self._phases:
            raise ValueError('captured phase required')
        if key == self._key:
            return self._output
        phase = self._phase(index)
        reference_display = self._reference.render(mask, color) if prepared is None else prepared.image
        reference_linear = self._reference._linear if prepared is None else prepared.linear
        output = reference_display.copy()
        bands = {}
        for block in phase['blocks']:
            if weights[block['plane']] != 0:
                bands.setdefault(block['band'], []).append(block)
        try:
            with os.fdopen(os.open(self.directory/phase['payload_file'], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size != phase['payload_bytes']:
                    raise ValueError('exact regular phase payload required')
                for band, blocks in bands.items():
                    # Reference owns its accumulator; never mutate it or chain
                    # phase deltas, even when frames are requested out of order.
                    baseline = reference_linear[band:band+32]
                    linear = baseline.copy()
                    for block in blocks:
                        stream.seek(block['offset'])
                        encoded = stream.read(block['compressed_bytes'])
                        if len(encoded) != block['compressed_bytes'] or _sha(encoded) != block['sha256']:
                            raise ValueError('delta block length/digest changed')
                        raw = decompress_into(encoded, self._workspace, block['raw_bytes'])
                        values = np.frombuffer(raw, dtype='<f8').reshape(block['height'], block['width'], 3)
                        if not np.isfinite(values).all():
                            raise ValueError('finite signed motion required')
                        y, x = block['y']-band, block['x']
                        linear[y:y+block['height'], x:x+block['width']] += values*weights[block['plane']]
                        self.stats['blocks_read'] += 1
                        del values, raw, encoded
                    if not np.isfinite(linear).all() or (linear < 0).any() or (linear > np.finfo(np.float32).max).any():
                        raise ValueError('invalid predicted motion radiance; no clipping')
                    # Most pixels inside a bounding rectangle did not change.
                    # Map every exactly changed pixel, not the whole band; no
                    # threshold, approximation or stale previous-phase pixels.
                    # Three channel comparisons avoid a reduction along tiny
                    # strided RGB rows. Every inequality is still retained.
                    dirty = ((linear[:, :, 0] != baseline[:, :, 0])
                             | (linear[:, :, 1] != baseline[:, :, 1])
                             | (linear[:, :, 2] != baseline[:, :, 2]))
                    output[band:band+32][dirty] = display_rgb(linear[dirty].astype(np.float32), self._reference.exposure)
                    self.stats['bands_mapped'] += 1
                    self.stats['pixels_mapped'] += int(dirty.sum())
        except OSError as error:
            raise ValueError('missing or unsafe motion payload') from error
        immutable = np.frombuffer(output.tobytes(), dtype=np.uint8).reshape(output.shape)
        self._key, self._output = key, immutable
        self.stats['frames'] += 1
        return immutable
