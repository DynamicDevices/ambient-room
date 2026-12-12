#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Lossless full-room capture retention, not rendering qualification.

Original captures are never deleted or changed. Recovery creates a new owned
directory. A verified, unchanged baseline is required to recover every patch.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import tempfile


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


diagnostic = module('full_room_archive_diagnostic', 'check-room-light-interactions.py')
# Only reuse the bounded lossless codec, never monitor-specific validators or
# archive formats. Full-room capture admission remains with its own reader.
shared = module('full_room_archive_codec', 'room-monitor-capture-archive.py')
FRAME_BYTES = 1920 * 1080 * 8
MAX_PATCH = FRAME_BYTES + FRAME_BYTES // 256 + 131072


def header(root, bundle):
    result, _ = diagnostic.read_capture(Path(root), verify_files=False, scene_bundle=bundle)
    return shared._read(Path(root)/'capture.json', 1024*1024), result


def compatible(target, baseline):
    for key in ('case', 'scene_sha256', 'graphics', 'width', 'height', 'exposure',
                'strip_rows', 'active', 'rows'):
        if target[key] != baseline[key]:
            raise ValueError('only motion phase may change: '+key)


def frame(root, row):
    raw = shared._read(Path(root)/row['file'], FRAME_BYTES)
    if len(raw) != FRAME_BYTES or shared._sha(raw) != row['sha256']:
        raise ValueError('source frame changed')
    return raw


def save(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)


def archive(root, baseline, parent, *, scene_bundle):
    root, baseline, parent = map(Path, (root, baseline, parent))
    raw, target = header(root, scene_bundle)
    base_raw, base = header(baseline, scene_bundle)
    compatible(target, base)
    destination = Path(tempfile.mkdtemp(prefix='full-room-archive-', dir=parent))
    rows = []
    for index, (current, seed_row) in enumerate(zip(target['completed'], base['completed'])):
        original, seed = frame(root, current), frame(baseline, seed_row)
        packed = shared.codec(original, seed, limit=MAX_PATCH)
        name = f'{index}.zst'
        save(destination/name, packed)
        # Re-read retained bytes, not just the compressor's in-memory output.
        restored = shared.codec(shared._read(destination/name, MAX_PATCH), seed,
                                decode=True, limit=FRAME_BYTES)
        if restored != original:
            raise ValueError('lossless patch recovery differs')
        rows.append(dict(file=name, bytes=len(packed), sha256=shared._sha(packed)))
    if header(root, scene_bundle)[0] != raw or header(baseline, scene_bundle)[0] != base_raw:
        raise ValueError('capture changed during archive')
    save(destination/'capture.json', raw)
    manifest = dict(schema=1, kind='ambient-room-full-lossless-capture-archive',
                    codec='zstd-patch-from', synthetic_fixture=True,
                    capture_sha256=shared._sha(raw), baseline_capture_sha256=shared._sha(base_raw),
                    files=rows, numerical_qualification=False)
    save(destination/'archive.json', (json.dumps(manifest, indent=2)+'\n').encode())
    return dict(directory=str(destination), files=len(rows), patch_bytes=sum(row['bytes'] for row in rows),
                originals_unchanged=True, numerical_qualification=False)


def restore(root, baseline, parent, *, scene_bundle):
    root, baseline, parent = map(Path, (root, baseline, parent))
    manifest_raw = shared._read(root/'archive.json', 1024*1024)
    manifest = shared._json(manifest_raw)
    shared._fields(manifest, 'schema kind codec synthetic_fixture capture_sha256 baseline_capture_sha256 files numerical_qualification')
    if (type(manifest['schema']) is not int or manifest['schema'] != 1 or
            manifest['kind'] != 'ambient-room-full-lossless-capture-archive' or
            manifest['codec'] != 'zstd-patch-from' or manifest['synthetic_fixture'] is not True or
            manifest['numerical_qualification'] is not False):
        raise ValueError('explicit full-room lossless archive required')
    raw, target = header(root, scene_bundle)
    base_raw, base = header(baseline, scene_bundle)
    compatible(target, base)
    if shared._sha(raw) != manifest['capture_sha256'] or shared._sha(base_raw) != manifest['baseline_capture_sha256']:
        raise ValueError('archive/baseline header changed')
    rows = manifest['files']
    if type(rows) is not list or len(rows) != len(target['completed']):
        raise ValueError('complete full-room archive required')
    for index, row in enumerate(rows):
        shared._fields(row, 'file bytes sha256')
        if (row['file'] != f'{index}.zst' or type(row['bytes']) is not int or
                not 0 < row['bytes'] <= MAX_PATCH or not shared._digest(row['sha256'])):
            raise ValueError('exact bounded patch layout required')
    destination = Path(tempfile.mkdtemp(prefix='full-room-restored-', dir=parent))
    for row, current, seed_row in zip(rows, target['completed'], base['completed']):
        packed = shared._read(root/row['file'], row['bytes'])
        if len(packed) != row['bytes'] or shared._sha(packed) != row['sha256']:
            raise ValueError('patch bytes changed')
        restored = shared.codec(packed, frame(baseline, seed_row), decode=True, limit=FRAME_BYTES)
        if len(restored) != FRAME_BYTES or shared._sha(restored) != current['sha256']:
            raise ValueError('recovered frame differs')
        save(destination/current['file'], restored)
    if (header(root, scene_bundle)[0] != raw or header(baseline, scene_bundle)[0] != base_raw or
            shared._read(root/'archive.json', 1024*1024) != manifest_raw):
        raise ValueError('archive changed during recovery')
    save(destination/'capture.json', raw)
    # Full byte AND strip verification of the newly recovered capture.
    diagnostic.read_capture(destination, scene_bundle=scene_bundle)
    return dict(directory=str(destination), files=len(rows), restored_sha256=shared._sha(raw),
                numerical_qualification=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('archive', 'restore'))
    parser.add_argument('root', type=Path)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('parent', type=Path)
    parser.add_argument('--scene-bundle', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps((archive if args.operation == 'archive' else restore)(
        args.root, args.baseline, args.parent, scene_bundle=args.scene_bundle)))
