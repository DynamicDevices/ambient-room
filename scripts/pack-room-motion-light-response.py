#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Pack exact-reference sparse motion coefficients from qualified captures.

Current synthetic capture packs remain fixtures, even if a full cycle exists.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'guest'))
from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_light_incremental import IncrementalLightResponse
from room_light_response import compile_response, response_key
from room_lz4 import decompress_into

spec = importlib.util.spec_from_file_location('motion_diagnostic', Path(__file__).with_name('check-room-motion-light-response.py'))
motion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(motion)
diagnostic = motion.diagnostic


def read_reference_strip(reference, strip):
    # One private strip, not a whole-cycle/frame cache. Copy every plane before
    # its decoder workspace is reused; block hashes remain mandatory per read.
    shape = (28, min(32, reference.height-strip*32), reference.width, 3)
    if shape[1] <= 0:
        raise ValueError('captured reference strip required')
    coefficients = np.empty(shape, dtype='<f4')
    for plane in range(28):
        record = reference._planes[plane]
        block = record['blocks'][strip]
        with os.fdopen(os.open(reference.directory/record['file'], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != record['bytes']:
                raise ValueError('exact regular reference plane required')
            stream.seek(block['offset'])
            encoded = stream.read(block['compressed_bytes'])
        if len(encoded) != block['compressed_bytes'] or _sha(encoded) != block['sha256']:
            raise ValueError('reference coefficient block changed')
        raw = decompress_into(encoded, reference._workspace, block['raw_bytes'])
        values = np.frombuffer(raw, dtype='<f4').reshape(coefficients.shape[1:])
        coefficients[plane] = values
    coefficients.setflags(write=False)
    return coefficients


def verify_reference_strip(reference, coefficients, strip):
    original = read_reference_strip(reference, strip)
    if (not isinstance(coefficients, np.ndarray) or coefficients.dtype != np.float32
            or coefficients.shape != original.shape
            or not np.array_equal(original.view('<u4'),
                                  np.ascontiguousarray(coefficients, dtype='<f4').view('<u4'))):
        raise ValueError('reference response differs from the original anchor capture')


def file_identity(path):
    digest, size = hashlib.sha256(), 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        # Derived from28 nonoverlapping1920x1080 RGB float64 planes plus
        # LZ4's per-block expansion bound, not an arbitrary storage quota.
        raw_max = 28*1920*1080*3*8
        if not stat.S_ISREG(info.st_mode) or info.st_size > raw_max+raw_max//255+28*34*16:
            raise ValueError('regular owned packing output required')
        remaining = info.st_size
        while remaining:
            chunk = stream.read(min(65536, remaining))
            if not chunk:
                raise ValueError('packing output truncated during verification')
            digest.update(chunk)
            size += len(chunk)
            remaining -= len(chunk)
        if stream.read(1) or size != info.st_size:
            raise ValueError('packing output changed during verification')
    return dict(bytes=size, sha256=digest.hexdigest())


def commit_exact(temporary, target):
    """Publish a newly generated file without overwriting an existing output."""
    try:
        os.link(temporary, target, follow_symlinks=False)
    except FileExistsError:
        if file_identity(temporary) != file_identity(target):
            raise ValueError('existing packing output differs; preserve it')
    Path(temporary).unlink()


def save_exact(target, payload):
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='packing-', suffix='.tmp', delete=False) as stream:
        stream.write(payload)
        temporary = Path(stream.name)
    commit_exact(temporary, target)


def checkpoint(destination, plan, completed):
    payload = (json.dumps(dict(schema=1, kind='ambient-room-motion-pack-progress', plan=plan, completed=completed), indent=2)+'\n').encode()
    with tempfile.NamedTemporaryFile(dir=destination, prefix='packing-', suffix='.tmp', delete=False) as stream:
        stream.write(payload)
        temporary = Path(stream.name)
    os.replace(temporary, destination/'packing.json')


def validate_plan_append(previous, plan):
    """Only a contiguous capture prefix may grow; existing bindings are exact."""
    for candidate in (previous, plan):
        _fields(candidate, 'reference_sha256 anchor_sha256 phases')
        if (not _digest(candidate['reference_sha256']) or not _digest(candidate['anchor_sha256'])
                or type(candidate['phases']) is not list or not 1<=len(candidate['phases'])<=320):
            raise ValueError('bounded contiguous capture plan required')
        for index, phase in enumerate(candidate['phases']):
            _fields(phase, 'index capture_sha256')
            if type(phase['index']) is not int or phase['index']!=index or not _digest(phase['capture_sha256']):
                raise ValueError('exact contiguous capture plan required')
    if (previous['reference_sha256']!=plan['reference_sha256']
            or previous['anchor_sha256']!=plan['anchor_sha256']
            or len(previous['phases'])>len(plan['phases'])
            or previous['phases']!=plan['phases'][:len(previous['phases'])]):
        raise ValueError('existing source/reference/capture prefix cannot change')


def recover(destination, plan, *, appendable=False):
    if type(appendable) is not bool:raise ValueError('explicit appendable packing mode required')
    if (destination/'motion.json').exists():
        raise ValueError('final bundle exists; preserve/reuse it, do not resume')
    progress = _json(_read(destination/'packing.json', 1024*1024))
    _fields(progress, 'schema kind plan completed')
    if (type(progress['schema']) is not int or progress['schema'] != 1
            or progress['kind'] != 'ambient-room-motion-pack-progress'
            or type(progress['completed']) is not list or len(progress['completed']) > len(plan['phases'])):
        raise ValueError('packing source/reference/phase plan changed')
    if appendable:
        validate_plan_append(progress['plan'], plan)
        if len(progress['completed'])>len(progress['plan']['phases']):
            raise ValueError('saved completion exceeds its original plan')
    elif progress['plan']!=plan:
        raise ValueError('packing source/reference/phase plan changed')
    for saved, expected in zip(progress['completed'], plan['phases']):
        _fields(saved, 'phase payload')
        phase = saved['phase']
        _fields(phase, 'index seconds file bytes sha256')
        _fields(saved['payload'], 'bytes sha256')
        index = expected['index']
        if (type(phase['index']) is not int or phase['index'] != index
                or type(phase['seconds']) not in (int, float) or phase['seconds'] != index/20 or phase['file'] != f'phase-{index}.json'
                or type(phase['bytes']) is not int or not 0 < phase['bytes'] <= 1024*1024):
            raise ValueError('ordered saved phase required')
        payload = _read(destination/phase['file'], phase['bytes'])
        if len(payload) != phase['bytes'] or _sha(payload) != phase['sha256']:
            raise ValueError('saved phase metadata changed')
        metadata = _json(payload)
        _fields(metadata, 'schema kind index seconds source_capture_sha256 payload_file payload_bytes blocks')
        if (type(metadata['schema']) is not int or metadata['schema'] != 1 or metadata['kind'] != 'ambient-room-motion-light-phase'
                or metadata['source_capture_sha256'] != expected['capture_sha256']
                or type(metadata['index']) is not int or metadata['index'] != index
                or type(metadata['seconds']) not in (int, float) or metadata['seconds'] != index/20
                or metadata['payload_file'] != f'phase-{index}.lz4'
                or type(metadata['payload_bytes']) is not int or metadata['payload_bytes'] < 0
                or type(saved['payload']['bytes']) is not int or metadata['payload_bytes'] != saved['payload']['bytes']
                or file_identity(destination/metadata['payload_file']) != saved['payload']):
            raise ValueError('saved phase payload/source changed')
    if progress['plan']!=plan:
        # Publish the extended plan only after all older files have revalidated.
        checkpoint(destination, plan, progress['completed'])
    return progress['completed']


def main(reference_path, anchor_path, paths, resume=None, *, clock=time.monotonic,
         scene_bundle=None, appendable=False):
    if type(appendable) is not bool:raise ValueError('explicit appendable packing mode required')
    started = clock()
    # Metadata discovery must not re-read every phase's complete raw captures
    # on every bounded invocation. capture_strip verifies each exact source
    # block as it is actually compiled below; saved outputs are hashed on resume.
    anchor, anchor_files = diagnostic.read_capture(anchor_path, verify_files=False,
                                                  scene_bundle=scene_bundle)
    now = 1796896800000
    stamp = datetime.fromtimestamp(now/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    snapshot = dict(schema=1, records=[{**row, 'observed_at': stamp, 'expires_at': now+90000} for row in anchor['active']])
    reference = IncrementalLightResponse(reference_path, expected_scene=anchor['scene_sha256'],
        expected_geometry=response_key(snapshot, now), expected_seconds=anchor['seconds'],
        max_asset_bytes=128*1024*1024, allow_fixture=True)
    if reference.exposure != anchor['exposure']:
        raise ValueError('capture/reference exposure mismatch')
    captures = [(anchor_path, anchor, anchor_files)]
    for path in paths:
        manifest, files = diagnostic.read_capture(path, verify_files=False,
                                                scene_bundle=scene_bundle)
        for key in ('case', 'scene_sha256', 'graphics', 'width', 'height', 'exposure', 'strip_rows', 'active', 'rows'):
            if manifest[key] != anchor[key]:
                raise ValueError('only motion phase may change: '+key)
        captures.append((path, manifest, files))
    captures.sort(key=lambda row: row[1]['seconds'])
    indices = [round(row[1]['seconds']*20) for row in captures]
    if len(set(indices)) != len(indices) or any(not 0 <= index < 320 or row[1]['seconds'] != index/20 for index, row in zip(indices, captures)):
        raise ValueError('unique exact20Hz phases required')
    result = dict(schema=6, kind='ambient-room-motion-light-response', synthetic_fixture=True,
        complete_cycle=indices == list(range(320)), scene_sha256=anchor['scene_sha256'],
        geometry_sha256=reference.geometry_sha256, reference_response_sha256=reference.manifest_sha256,
        reference_seconds=anchor['seconds'], width=1920, height=1080, fps=20, period=16, phases=[])
    plan = dict(reference_sha256=reference.manifest_sha256, anchor_sha256=_sha(_read(anchor_path/'capture.json', 1024*1024)),
        phases=[dict(index=index, capture_sha256=_sha(_read(path/'capture.json', 1024*1024)))
                for index, (path, _, _) in zip(indices, captures)])
    if appendable:validate_plan_append(plan,plan)
    if resume is None:
        destination = Path(tempfile.mkdtemp(prefix='motion-light-response-', dir=anchor_path))
        completed = []
        checkpoint(destination, plan, completed)
    else:
        destination = Path(resume)
        if (destination.is_symlink() or destination.parent.resolve() != anchor_path.resolve()
                or not destination.name.startswith('motion-light-response-')):
            raise ValueError('exact owned candidate under anchor required')
        completed = recover(destination, plan, appendable=appendable)
    result['phases'] = [row['phase'] for row in completed]
    print(json.dumps(dict(phase='motion-pack-ready', phases=len(captures), directory=str(destination))), flush=True)
    total = sum(row['payload']['bytes'] for row in completed)
    anchor_verified = False
    for position, (index, (path, manifest, files)) in enumerate(zip(indices, captures)):
        if position < len(completed):
            continue
        if clock()-started > 150:
            return dict(directory=str(destination), complete=False, phases=len(completed),
                        planned_phases=len(indices), compressed_bytes=total, synthetic_fixture=True)
        phase = dict(schema=1, kind='ambient-room-motion-light-phase', index=index, seconds=index/20,
            source_capture_sha256=_sha(_read(path/'capture.json', 1024*1024)),
            payload_file=f'phase-{index}.lz4', payload_bytes=0, blocks=[])
        with tempfile.NamedTemporaryFile(dir=destination, prefix=f'phase-{index}-', suffix='.partial', delete=False) as stream:
            temporary = Path(stream.name)
            for strip, band in enumerate(range(0, 1080, 32)):
                if not anchor_verified:
                    before_samples = diagnostic.capture_strip(anchor, anchor_files, strip, band, basis_only=True)
                    before = compile_response(before_samples)
                    del before_samples
                    verify_reference_strip(reference, before, strip)
                else:
                    before = read_reference_strip(reference, strip)
                if path == anchor_path:
                    continue
                after_samples = diagnostic.capture_strip(manifest, files, strip, band, basis_only=True)
                after = compile_response(after_samples)
                del after_samples
                def emit(block, encoded):
                    block.update(band=band, y=band+block['y'], offset=stream.tell())
                    stream.write(encoded)
                    phase['blocks'].append(block)
                motion.roundtrip_strip(before, after, emit=emit)
            phase['payload_bytes'] = stream.tell()
        commit_exact(temporary, destination/phase['payload_file'])
        payload = (json.dumps(phase, separators=(',', ':'))+'\n').encode()
        name = f'phase-{index}.json'
        save_exact(destination/name, payload)
        descriptor = dict(index=index, seconds=index/20, file=name, bytes=len(payload), sha256=_sha(payload))
        result['phases'].append(descriptor)
        completed.append(dict(phase=descriptor, payload=file_identity(destination/phase['payload_file'])))
        checkpoint(destination, plan, completed)
        anchor_verified = True
        total += phase['payload_bytes']
    if appendable and not result['complete_cycle']:
        return dict(directory=str(destination), complete=False, awaiting_capture=True,
                    phases=len(indices), planned_phases=len(indices), compressed_bytes=total, synthetic_fixture=True)
    payload = (json.dumps(result, indent=2)+'\n').encode()
    save_exact(destination/'motion.json', payload)
    return dict(directory=str(destination), manifest_sha256=_sha(payload), compressed_bytes=total,
                phases=len(indices), complete=True, complete_cycle=result['complete_cycle'], synthetic_fixture=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('anchor', type=Path)
    parser.add_argument('captures', nargs='+', type=Path)
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--appendable', action='store_true',
                        help='Compile a contiguous capture prefix; finalize only when all320 phases exist')
    parser.add_argument('--scene-bundle', type=Path,
                        help='Exact saved candidate; defaults to the frozen served bundle')
    args = parser.parse_args()
    def deadline(signum, frame):
        raise TimeoutError('finite motion packing exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        print(json.dumps(main(args.reference, args.anchor, args.captures, args.resume,
                              scene_bundle=args.scene_bundle, appendable=args.appendable), separators=(',', ':')))
    finally:
        signal.alarm(0)
