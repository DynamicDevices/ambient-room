# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Exact-plan, immutable phase receipts for finite offline reference checks."""
import json
import os
from pathlib import Path
import stat
import tempfile

from room_animation_assets import _fields, _json, _read


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()


def save_exact(path, value):
    payload = encoded(value)
    # Publish only a completely written receipt, without replacing another one.
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='reference-', suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        try:
            os.link(temporary, path, follow_symlinks=False)
        except FileExistsError:
            if _read(path, 1024*1024) != payload:
                raise ValueError('conflicting reference receipt; preserve it')
    finally:
        temporary.unlink()


class ReferenceProgress:
    def __init__(self, directory, plan):
        self.directory, self.plan = Path(directory), plan
        self.directory.mkdir(mode=0o700, exist_ok=True)
        if not stat.S_ISDIR(self.directory.lstat().st_mode):
            raise ValueError('reference checkpoint must be a real directory')
        indices = [row['index'] for row in plan['phases']]
        if not indices or indices != sorted(set(indices)):
            raise ValueError('ordered unique reference phases required')
        save_exact(self.directory/'plan.json', plan)
        self.completed, self.comparisons = [], []
        missing = False
        for phase in plan['phases']:
            target = self.directory/f'phase-{phase["index"]}.json'
            try:
                target.lstat()
            except FileNotFoundError:
                missing = True
                continue
            if missing:
                raise ValueError('reference receipts must form an exact prefix')
            receipt = _json(_read(target, 1024*1024))
            self._validate(phase, receipt)
            self.completed.append(phase['index'])
            self.comparisons.extend(receipt['comparisons'])

    def _validate(self, phase, receipt):
        _fields(receipt, 'index capture_sha256 comparisons')
        if (type(receipt['index']) is not int or receipt['index'] != phase['index']
                or receipt['capture_sha256'] != phase['capture_sha256']):
            raise ValueError('reference receipt source mismatch')
        rows = receipt['comparisons']
        if (type(rows) is not list or not rows or any(type(row) is not dict for row in rows)
                or [row.get('id') for row in rows] != phase['case_ids']):
            raise ValueError('every exact held-out case is required')
        for row in rows:
            _fields(row, 'index id max_display_error pixels_over_1')
            if (type(row['index']) is not int or row['index'] != phase['index']
                    or type(row['max_display_error']) is not int or not 0 <= row['max_display_error'] <= 1
                    or type(row['pixels_over_1']) is not int or row['pixels_over_1'] != 0):
                raise ValueError('reference comparison failed; receipt preserved')

    def commit(self, index, comparisons):
        phase = self.plan['phases'][len(self.completed)]
        if type(index) is not int or index != phase['index']:
            raise ValueError('next exact reference phase required')
        receipt = dict(index=index, capture_sha256=phase['capture_sha256'], comparisons=comparisons)
        # Retain failed comparison evidence, but never accept it on resume.
        save_exact(self.directory/f'phase-{index}.json', receipt)
        self._validate(phase, receipt)
        self.completed.append(index)
        self.comparisons.extend(comparisons)

    @property
    def complete(self):
        return len(self.completed) == len(self.plan['phases'])
