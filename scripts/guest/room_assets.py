#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Exact-state immutable radiance asset loading; no network or device controls.

A loader pass is not complete catalogue coverage, qualification or authority to
broadcast. Diagnostic fixture manifests are rejected unless explicitly enabled.
The caller supplies its actual asset memory allowance and frozen scene digest.
"""
from dataclasses import dataclass
import hashlib
import io
import json
import math
from pathlib import Path
import re

import numpy as np

from room_compositor import RadiancePatch, render_plan
from room_native_compositor import create_compositor
from room_state import unique


def _digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def state_key(snapshot, now, wardrobe_pose=None):
    """Artwork context without timestamps, household bindings or credentials.

    Unknown wardrobe observation holds the last model pose in the browser, so
    its resolved pose must be supplied explicitly; unknown must not mean closed.
    State keys retain unknown/unavailable distinctions and remove stale extras.
    """
    plan = render_plan(snapshot, now)
    observed_door = plan['wardrobe']
    if observed_door in ('open', 'closed'):
        if wardrobe_pose is not None and wardrobe_pose != observed_door:
            raise ValueError('wardrobe pose contradicts observation')
        wardrobe_pose = observed_door
    if wardrobe_pose not in ('open', 'closed'):
        raise ValueError('explicit last model wardrobe pose required for unknown state')
    channels = {}
    for channel, row in plan['observations'].items():
        value = row['value']
        if channel == 'cheerlights.color' and isinstance(value, str):
            value = value.lower()
        if channel == 'heating.temperature' and type(value) in (float, int):
            value = float(value)
        item = {'value': value}
        if channel.startswith('printers.'):
            progress = plan['printers'][channel.split('.')[1]]['progress']
            if progress is not None:
                item['progress'] = float(progress)
        if channel == 'heating.temperature' and plan['heating']['unit'] is not None:
            item['unit'] = plan['heating']['unit']
        channels[channel] = item
    context = {'schema': 1, 'channels': channels, 'wardrobe_pose': wardrobe_pose}
    encoded = json.dumps(context, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class Cohort:
    state_sha256: str
    scene_sha256: str
    background: np.ndarray
    patches: tuple
    exposure: float
    fps: float
    frames: int
    asset_bytes: int
    synthetic_fixture: bool

    def compositor(self, *, backend='rust', native_executable=None):
        return create_compositor(self.background, self.exposure, backend=backend,
                                 executable=native_executable)


def load_cohort(manifest_path, *, expected_state, expected_scene, max_asset_bytes,
                expected_size=(1920, 1080), allow_fixture=False):
    """Load one exact reviewed context, never a nearest-state fallback.

    max_asset_bytes is an allocation bound derived by the caller from its real
    runtime budget, not an assertion that the whole encoder fits that budget.
    Each NPY header is checked before decoding and payloads stay bytes-backed.
    """
    if (not _digest(expected_state) or not _digest(expected_scene)
            or type(max_asset_bytes) is not int or max_asset_bytes <= 0
            or type(allow_fixture) is not bool):
        raise ValueError('exact state/scene digests and asset allowance required')
    manifest_path = Path(manifest_path)
    if manifest_path.is_symlink():
        raise ValueError('manifest symlink refused')
    directory = manifest_path.parent.resolve(strict=True)
    if manifest_path.stat().st_size > max_asset_bytes:
        raise ValueError('manifest exceeds caller memory allowance')
    with manifest_path.open('r') as stream:
        manifest = json.load(stream, object_pairs_hook=unique)
    fields = {'schema', 'kind', 'synthetic_fixture', 'state_sha256', 'scene_sha256',
              'width', 'height', 'exposure', 'fps', 'frames', 'background', 'tiles'}
    if (type(manifest) is not dict or set(manifest) != fields
            or type(manifest['schema']) is not int or manifest['schema'] != 2
            or manifest['kind'] != 'ambient-room-radiance-cohort'
            or type(manifest['synthetic_fixture']) is not bool
            or manifest['synthetic_fixture'] and not allow_fixture
            or manifest['state_sha256'] != expected_state or manifest['scene_sha256'] != expected_scene):
        raise ValueError('wrong state/scene, fixture or unsupported manifest')
    width, height, count, fps = (manifest[name] for name in ('width', 'height', 'frames', 'fps'))
    if (any(type(value) is not int or value <= 0 for value in (width, height, count))
            or (width, height) != expected_size or width > 1920 or height > 1080
            or type(fps) not in (float, int) or not math.isfinite(fps) or not 0 < fps <= 20
            or type(manifest['exposure']) not in (float, int)
            or not math.isfinite(manifest['exposure'])
            or not 0 < manifest['exposure'] < np.finfo(np.float32).max / 65504
            or type(manifest['tiles']) is not list):
        raise ValueError('invalid cohort dimensions, cadence or exposure')
    used = 0
    filenames = set()

    def array(record, shape, fields):
        nonlocal used
        if (type(record) is not dict or set(record) != fields
                or not _digest(record['sha256']) or not isinstance(record['file'], str)
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*\.npy', record['file'])
                or record['file'] in filenames):
            raise ValueError('unique flat typed asset record required')
        filenames.add(record['file'])
        path = directory / record['file']
        if path.is_symlink() or path.resolve(strict=True).parent != directory:
            raise ValueError('asset escaped cohort directory')
        data_bytes = math.prod(shape) * 4
        # NumPy's public NPY reader defaults to a10000-byte maximum header.
        # Include that actual parser bound, magic/version and length fields.
        size = path.stat().st_size
        if size < data_bytes or size > data_bytes + 10012 or used + size > max_asset_bytes:
            raise ValueError('asset exceeds expected shape or caller memory allowance')
        with path.open('rb') as stream:
            payload = stream.read(size + 1)
        if len(payload) != size or hashlib.sha256(payload).hexdigest() != record['sha256']:
            raise ValueError('asset length/digest changed')
        stream = io.BytesIO(payload)
        version = np.lib.format.read_magic(stream)
        readers = {(1, 0): np.lib.format.read_array_header_1_0,
                   (2, 0): np.lib.format.read_array_header_2_0}
        if version not in readers:
            raise ValueError('supported NPY version required')
        actual_shape, fortran, dtype = readers[version](stream)
        if dtype != np.dtype('<f4') or fortran or actual_shape != shape or stream.tell() + data_bytes != size:
            raise ValueError('wrong NPY shape, type, order or trailing data')
        value = np.frombuffer(payload, dtype='<f4', offset=stream.tell()).reshape(shape)
        if not np.isfinite(value).all():
            raise ValueError('finite scene-linear data required')
        used += len(payload)
        return value

    background = array(manifest['background'], (height, width, 3),
                       {'file', 'sha256', 'context_sha256'})
    context = hashlib.sha256(background.tobytes()).hexdigest()
    if context != manifest['background']['context_sha256'] or (background < 0).any():
        raise ValueError('wrong/nonphysical background context')
    patches = []
    rectangles = []
    for tile in manifest['tiles']:
        if (type(tile) is not dict or set(tile) != {'file', 'sha256', 'x', 'y', 'width', 'height'}
                or any(type(tile[key]) is not int for key in ('x', 'y', 'width', 'height'))):
            raise ValueError('integer typed tile geometry required')
        x, y, w, h = (tile[key] for key in ('x', 'y', 'width', 'height'))
        if not (0 <= x < width and 0 <= y < height and 0 < w <= width - x and 0 < h <= height - y):
            raise ValueError('tile outside spherical output')
        if any(x < px + pw and px < x + w and y < py + ph and py < y + h
               for px, py, pw, ph in rectangles):
            raise ValueError('overlapping radiance tiles require joint repacking')
        rectangles.append((x, y, w, h))
        frames = array(tile, (count, h, w, 3), {'file', 'sha256', 'x', 'y', 'width', 'height'})
        patches.append(RadiancePatch(frames=frames, x=x, y=y, fps=fps, background_sha256=context))
    return Cohort(expected_state, expected_scene, background, tuple(patches),
                  manifest['exposure'], fps, count, used, manifest['synthetic_fixture'])
