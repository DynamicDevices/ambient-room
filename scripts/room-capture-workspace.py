#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""One original or independently restored full-room validation workspace."""
from contextlib import contextmanager
from pathlib import Path
import importlib.util

spec = importlib.util.spec_from_file_location('workspace_retirement', Path(__file__).with_name('retire-room-light-capture.py'))
retirement = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retirement)
archive = retirement.archive


@contextmanager
def capture_workspace(root, *, scene_bundle):
    root = Path(root)
    receipt = root/'raw-retirement.json'
    if not receipt.exists() and not receipt.is_symlink():
        # Preserve the original checker's read-only input contract. Without a
        # retirement receipt, it must validate the original capture itself;
        # this wrapper grants no archive recovery or cleanup rights.
        yield root
        return
    root = retirement.owned(root, 'joint-light-')
    raw, target = archive.header(root, scene_bundle)
    present = [(root/row['file']).exists() for row in target['completed']]
    if all(present):
        # The existing numerical checker remains responsible for validating
        # original source bytes. Never bypass it with a directory/receipt claim.
        yield root
        return
    if any(present):
        raise ValueError('partially retired capture needs explicit recovery')
    marker = archive.shared._json(archive.shared._read(root/'raw-retirement.json', 1024*1024))
    if marker.get('complete') is not True or marker.get('capture_sha256') != archive.shared._sha(raw):
        raise ValueError('completed source-bound retirement required')
    bundle = retirement.owned(marker['archive'], 'full-room-archive-')
    baseline = retirement.owned(marker['baseline'], 'joint-light-')
    if (marker.get('archive_sha256') != archive.shared._sha(archive.shared._read(bundle/'archive.json', 1024*1024)) or
            archive.header(bundle, scene_bundle)[0] != raw):
        raise ValueError('retirement archive changed')
    result = archive.restore(bundle, baseline, retirement.ROOT, scene_bundle=scene_bundle)
    restored = retirement.owned(result['directory'], 'full-room-restored-')
    try:
        yield restored
    finally:
        # Refuse changed frames or metadata; never recursively delete a caller's
        # files or use the original capture path as a temporary workspace.
        retirement.remove_frames(restored, target, raw, remove_directory=True)
