#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""One-frame compressed radiance cache. No network, device or sender access.

The caller supplies an asset-payload allocation allowance, not a whole-process
memory guarantee. Qualify the actual compositor/encoder cgroup separately.
Fixtures are rejected by default. Exact state and source identity are required.
"""
from dataclasses import dataclass
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import zlib

import numpy as np

from room_compositor import RadiancePatch
from room_native_compositor import create_compositor
from room_state import unique


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _json(data):
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def _fields(value, fields):
    if type(value) is not dict or set(value) != set(fields.split()):
        raise ValueError('exact typed fields required')


def _read(path, limit):
    """Hash/decode the bytes read from one no-follow regular-file descriptor."""
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                raise ValueError('regular asset exceeds payload allowance')
            data = stream.read(info.st_size + 1)
            if len(data) != info.st_size:
                raise ValueError('asset length changed')
    except OSError as error:
        raise ValueError('missing or unsafe asset') from error
    return data


@dataclass(frozen=True)
class _Frame:
    tiles: tuple
    file: str
    sha256: str
    raw_bytes: int
    compressed_bytes: int


class AnimationAssets:
    def __init__(self, manifest_path, *, expected_state, expected_scene,
                 max_asset_bytes, expected_size=(1920, 1080), allow_fixture=False):
        if (not _digest(expected_state) or not _digest(expected_scene)
                or type(max_asset_bytes) is not int or max_asset_bytes <= 0
                or type(allow_fixture) is not bool):
            raise ValueError('exact context and positive payload allowance required')
        path = Path(manifest_path)
        if path.parent.is_symlink():
            raise ValueError('symlink directory refused')
        self.directory = path.parent.resolve(strict=True)
        data = _read(self.directory / path.name, max_asset_bytes)
        manifest = _json(data)
        _fields(manifest, 'schema kind synthetic_fixture state_sha256 scene_sha256 width height exposure fps frames background frame_records')
        if (type(manifest['schema']) is not int or manifest['schema'] != 3
                or manifest['kind'] != 'ambient-room-compressed-animation'
                or type(manifest['synthetic_fixture']) is not bool
                or manifest['synthetic_fixture'] and not allow_fixture
                or manifest['state_sha256'] != expected_state or manifest['scene_sha256'] != expected_scene):
            raise ValueError('wrong context, schema or unqualified fixture')
        width, height, count, fps, exposure = (manifest[key] for key in ('width', 'height', 'frames', 'fps', 'exposure'))
        if (any(type(value) is not int for value in (width, height, count))
                or not 0 < width <= 1920 or not 0 < height <= 1080 or count <= 0
                or (width, height) != expected_size
                or type(fps) not in (int, float) or not math.isfinite(fps) or not 0 < fps <= 20
                or type(exposure) not in (int, float) or not math.isfinite(exposure) or exposure <= 0
                or type(manifest['frame_records']) is not list or len(manifest['frame_records']) != count):
            raise ValueError('invalid dimensions, timing or incomplete frame catalogue')
        self.width, self.height, self.fps, self.frames, self.exposure = width, height, fps, count, exposure
        self.state_sha256, self.scene_sha256 = expected_state, expected_scene
        self.synthetic_fixture = manifest['synthetic_fixture']
        self.max_asset_bytes = max_asset_bytes
        self.metadata_bytes = len(data)
        names = {path.name}

        def asset(record, suffix, fields):
            _fields(record, fields)
            name = record['file']
            if (type(name) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*\.' + suffix, name)
                    or name in names or not _digest(record['sha256'])):
                raise ValueError('unique flat asset and digest required')
            names.add(name)
            return self.directory / name

        record = manifest['background']
        background_path = asset(record, 'npy', 'file sha256 context_sha256')
        if not _digest(record['context_sha256']):
            raise ValueError('background context digest required')
        # NPY public header parser bound:10000 bytes plus magic/version/length.
        raw_size = width * height * 3 * 4
        background_bytes = _read(background_path, min((max_asset_bytes - self.metadata_bytes)//2, raw_size + 10012))
        if _sha(background_bytes) != record['sha256']:
            raise ValueError('background digest mismatch')
        stream = io.BytesIO(background_bytes)
        version = np.lib.format.read_magic(stream)
        readers = {(1, 0): np.lib.format.read_array_header_1_0, (2, 0): np.lib.format.read_array_header_2_0}
        if version not in readers:
            raise ValueError('unsupported NPY version')
        shape, fortran, dtype = readers[version](stream)
        if (shape != (height, width, 3) or dtype.str != '<f4' or fortran
                or stream.tell() + raw_size != len(background_bytes)):
            raise ValueError('wrong background layout')
        self.background = np.frombuffer(background_bytes, dtype='<f4', offset=stream.tell()).reshape(shape)
        del stream
        if not np.isfinite(self.background).all() or (self.background < 0).any() or _sha(self.background.tobytes()) != record['context_sha256']:
            raise ValueError('wrong or nonphysical background')
        self.background_sha256 = record['context_sha256']
        self.background_bytes = len(background_bytes)
        specs = []
        for index, record in enumerate(manifest['frame_records']):
            metadata = _read(asset(record, 'json', 'file sha256'), max_asset_bytes - self.background_bytes - self.metadata_bytes)
            self.metadata_bytes += len(metadata)
            if _sha(metadata) != record['sha256']:
                raise ValueError('frame metadata digest mismatch')
            frame = _json(metadata)
            _fields(frame, 'schema index tiles payload')
            if type(frame['schema']) is not int or frame['schema'] != 1 or type(frame['index']) is not int or frame['index'] != index or type(frame['tiles']) is not list:
                raise ValueError('ordered complete frame metadata required')
            tiles, seen = [], set()
            for tile in frame['tiles']:
                if type(tile) is not list or len(tile) != 4 or any(type(v) is not int for v in tile):
                    raise ValueError('integer grid tile required')
                x, y, w, h = tile
                if (not 0 <= x < width or not 0 <= y < height or x % 64 or y % 64
                        or w != min(64, width-x) or h != min(64, height-y) or (x, y) in seen):
                    raise ValueError('disjoint aligned exact grid tiles required')
                seen.add((x, y))
                tiles.append(tuple(tile))
            payload = frame['payload']
            payload_path = asset(payload, 'zlib', 'file sha256 raw_bytes')
            raw_bytes = sum(w*h*3*4 for x, y, w, h in tiles)
            if type(payload['raw_bytes']) is not int or payload['raw_bytes'] != raw_bytes:
                raise ValueError('derived payload length mismatch')
            # Opening with no-follow here also rejects FIFO/directory/symlinks
            # before metadata acceptance. Payload is read/hashed only on demand.
            try:
                info = payload_path.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('regular compressed payload required')
            except OSError as error:
                raise ValueError('missing compressed payload') from error
            specs.append(_Frame(tuple(tiles), payload['file'], payload['sha256'], raw_bytes, info.st_size))
        self.specs = tuple(specs)
        # Conservative simultaneous byte-buffer allowance. Python/NumPy object
        # overhead and compositor/encoder allocations require separate RSS/cgroup
        # qualification; this intentionally makes no aggregate memory claim.
        for spec in specs:
            if self.background_bytes + self.metadata_bytes + 2*spec.compressed_bytes + 2*(spec.raw_bytes+1) > max_asset_bytes:
                raise ValueError('decoded frame exceeds caller payload allowance')
        self._index, self._patches = None, ()

    def compositor(self, *, backend='rust', native_executable=None):
        return create_compositor(self.background, self.exposure, backend=backend,
                                 executable=native_executable)

    def frame(self, index):
        if type(index) is not int or not 0 <= index < self.frames:
            raise ValueError('declared integer frame index required')
        if self._index == index:
            return self._patches
        # Release the old cache before allocating its replacement. A caller
        # retaining old returned views owns those additional allocations.
        self._index, self._patches = None, ()
        spec = self.specs[index]
        compressed = _read(self.directory / spec.file, spec.compressed_bytes)
        if len(compressed) != spec.compressed_bytes or _sha(compressed) != spec.sha256:
            raise ValueError('compressed frame digest/length changed')
        try:
            decoder = zlib.decompressobj()
            raw = decoder.decompress(compressed, spec.raw_bytes + 1)
        except zlib.error as error:
            raise ValueError('invalid compressed frame') from error
        if (len(raw) != spec.raw_bytes or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail):
            raise ValueError('wrong expansion length, incomplete or trailing stream')
        patches, offset = [], 0
        for x, y, w, h in spec.tiles:
            value = np.frombuffer(raw, dtype='<f4', offset=offset, count=w*h*3).reshape(1, h, w, 3)
            patches.append(RadiancePatch(value, x, y, self.background_sha256, self.fps))
            offset += w*h*3*4
        self._index, self._patches = index, tuple(patches)
        return self._patches

    def at(self, seconds):
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError('finite nonnegative animation time required')
        # Remove floating remainder noise at exact frame boundaries, without
        # quantizing animation beyond its declared sample rate.
        return self.frame(int(round((seconds % (self.frames/self.fps))*self.fps, 9)) % self.frames)
