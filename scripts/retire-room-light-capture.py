#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Retire only compiled synthetic raw frames with verified lossless recovery.

Keep the anchor, original capture metadata, archive and a private receipt.
An interrupted retirement stops; recover explicitly from the saved archive.
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import tempfile

import importlib.util


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


archive = load('retirement_archive', 'room-light-capture-archive.py')
packer = load('retirement_packer', 'pack-room-motion-light-response.py')
ROOT = Path(__file__).resolve().parents[1]/'artifacts/full-room-production'


def owned(path, prefix):
    path = Path(path).absolute()
    if (path.is_symlink() or path.parent.resolve() != ROOT.resolve() or
            not re.fullmatch(re.escape(prefix)+r'[A-Za-z0-9_]+', path.name) or
            not path.is_dir()):
        raise ValueError('exact owned generated directory required')
    return path.resolve(strict=True)


def compiled(packing, baseline, raw, target):
    packing = Path(packing).absolute()
    if (packing.is_symlink() or packing.parent.resolve() != baseline or
            not re.fullmatch(r'motion-light-response-[A-Za-z0-9_]+', packing.name)):
        raise ValueError('owned motion pack under preserved anchor required')
    progress = archive.shared._json(archive.shared._read(packing/'packing.json', 1024*1024))
    if progress['plan']['anchor_sha256'] != archive.shared._sha(archive.shared._read(baseline/'capture.json', 1024*1024)):
        raise ValueError('packed anchor changed')
    records = packer.recover(packing, progress['plan'], appendable=True)
    index = round(target['seconds']*20)
    if index <= 0 or target['seconds'] != index/20 or not any(row['phase']['index'] == index for row in records):
        raise ValueError('completed non-anchor phase required')
    if progress['plan']['phases'][index]['capture_sha256'] != archive.shared._sha(raw):
        raise ValueError('compiled capture differs')
    return index


def read_at(fd, name, size):
    descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != size:
            raise ValueError('unchanged regular generated file required')
        raw = stream.read(size+1)
        if len(raw) != size:
            raise ValueError('generated file changed')
        return raw, info


def remove_frames(root, target, header, *, remove_directory=False):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if read_at(fd, 'capture.json', len(header))[0] != header:
            raise ValueError('capture changed before retirement')
        verified = []
        # Validate ALL exact frames before removing any. Pinned directory fd
        # and final no-follow/stat checks prevent path/symlink redirection.
        for index, row in enumerate(target['completed']):
            name = row['file']
            if name != f'frame-{index}.rgba16':
                raise ValueError('ordered generated raw frame names required')
            raw, info = read_at(fd, name, archive.FRAME_BYTES)
            if archive.shared._sha(raw) != row['sha256']:
                raise ValueError('raw frame changed before retirement')
            verified.append((name, info))
        for name, before in verified:
            now = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if (now.st_dev, now.st_ino, now.st_size, now.st_mtime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns):
                raise ValueError('raw frame replaced before unlink')
            os.unlink(name, dir_fd=fd)
        os.fsync(fd)
        if remove_directory:
            if read_at(fd, 'capture.json', len(header))[0] != header:
                raise ValueError('recovery metadata changed before cleanup')
            os.unlink('capture.json', dir_fd=fd)
            parent_fd = os.open(Path(root).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                actual = os.stat(Path(root).name, dir_fd=parent_fd, follow_symlinks=False)
                pinned = os.fstat(fd)
                if (actual.st_dev, actual.st_ino) != (pinned.st_dev, pinned.st_ino):
                    raise ValueError('recovery directory replaced before cleanup')
                os.rmdir(Path(root).name, dir_fd=parent_fd)
                os.fsync(parent_fd)
            finally:
                os.close(parent_fd)
    finally:
        os.close(fd)


def retire(root, baseline, bundle, packing, *, scene_bundle):
    root = owned(root, 'joint-light-')
    baseline = owned(baseline, 'joint-light-')
    bundle = owned(bundle, 'full-room-archive-')
    if root == baseline:
        raise ValueError('never retire the lighting anchor')
    raw, target = archive.header(root, scene_bundle)
    if target['seconds'] <= 0:
        raise ValueError('never retire phase zero')
    index = compiled(packing, baseline, raw, target)
    if archive.header(bundle, scene_bundle)[0] != raw:
        raise ValueError('archive belongs to another capture')
    receipt = root/'raw-retirement.json'
    if receipt.exists() or receipt.is_symlink():
        raise ValueError('existing retirement receipt; reconcile, never retry blindly')
    # Independent recovery uses the real full-frame and strip validator.
    recovery = archive.restore(bundle, baseline, ROOT, scene_bundle=scene_bundle)
    restored = owned(recovery['directory'], 'full-room-restored-')
    manifest_raw = archive.shared._read(bundle/'archive.json', 1024*1024)
    manifest = archive.shared._json(manifest_raw)
    # Flush the preserved recovery dependencies before retiring working copies.
    paths = [baseline/'capture.json', bundle/'archive.json', bundle/'capture.json']
    paths += [baseline/row['file'] for row in target['completed']]
    paths += [bundle/row['file'] for row in manifest['files']]
    for path in paths:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    result = dict(schema=1, kind='ambient-room-raw-retirement', complete=False,
                  capture_sha256=archive.shared._sha(raw), phase=index,
                  archive=str(bundle), archive_sha256=archive.shared._sha(manifest_raw),
                  baseline=str(baseline), packing=str(Path(packing).resolve()),
                  files=len(target['completed']), numerical_qualification=False)
    with receipt.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    for path in (root, baseline, bundle):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    remove_frames(root, target, raw)
    # Metadata cleanup also uses pinned, no-follow directory descriptors.
    remove_frames(restored, target, raw, remove_directory=True)
    result['complete'] = True
    with tempfile.NamedTemporaryFile(dir=root, prefix='retirement-', delete=False) as stream:
        stream.write((json.dumps(result, indent=2)+'\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
        temporary = stream.name
    os.replace(temporary, receipt)
    print(json.dumps(dict(receipt=str(receipt), removed_raw_frames=result['files'], recoverable=True)))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'baseline', 'archive', 'packing'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--scene-bundle', type=Path, required=True)
    args = parser.parse_args()
    retire(args.root, args.baseline, args.archive, args.packing, scene_bundle=args.scene_bundle)
