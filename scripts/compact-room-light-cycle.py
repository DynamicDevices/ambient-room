#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""One finite capture-prefix pack/archive/retirement batch. Never a watcher."""
import argparse
import json
from pathlib import Path
import re
import signal

import importlib.util


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


retirement = load('cycle_retirement', 'retire-room-light-capture.py')
archive = retirement.archive
packer = retirement.packer


def main(cycle, reference, packing, scene_bundle):
    cycle, reference, packing, scene_bundle = map(Path, (cycle, reference, packing, scene_bundle))
    catalog = archive.shared._json(archive.shared._read(cycle/'cycle.json', 1024*1024))
    if (catalog.get('schema') != 1 or catalog.get('kind') != 'ambient-room-light-cycle-capture' or
            catalog.get('synthetic_fixture') is not True or catalog.get('scene_sha256') != archive.shared._sha(scene_bundle.read_bytes()) or
            (catalog.get('width'), catalog.get('height'), catalog.get('fps'), catalog.get('period')) != (1920, 1080, 20, 16)):
        raise ValueError('actual source-bound full-room cycle required')
    paths = []
    for index, row in enumerate(catalog['phases']):
        if row['index'] != index or row['seconds'] != index/20 or not re.fullmatch(r'joint-light-[A-Za-z0-9]+', row['directory']):
            raise ValueError('contiguous exact capture prefix required')
        if not row['complete']:
            break
        root = retirement.owned(retirement.ROOT/row['directory'], 'joint-light-')
        if archive.shared._sha(archive.shared._read(root/'capture.json', 1024*1024)) != row['capture_sha256']:
            raise ValueError('cycle capture metadata changed')
        paths.append(root)
    if not paths:
        raise ValueError('complete anchor required')
    baseline = paths[0]
    result = packer.main(reference, baseline, paths[1:], resume=packing,
                         scene_bundle=scene_bundle, appendable=True)
    if result.get('phases') != len(paths):
        raise ValueError('packing incomplete; preserve progress before another capture batch')
    retired = 0
    for root in paths[1:]:
        marker = root/'raw-retirement.json'
        if marker.exists() or marker.is_symlink():
            record = archive.shared._json(archive.shared._read(marker, 1024*1024))
            bundle = retirement.owned(record['archive'], 'full-room-archive-')
            if (record.get('complete') is not True or record.get('capture_sha256') !=
                    archive.shared._sha(archive.shared._read(root/'capture.json', 1024*1024)) or
                    record.get('archive_sha256') != archive.shared._sha(archive.shared._read(bundle/'archive.json', 1024*1024)) or
                    Path(record['baseline']).resolve() != baseline or
                    any((root/f'frame-{i}.rgba16').exists() for i in range(40))):
                raise ValueError('retirement changed/incomplete; reconcile without automatic retry')
            continue
        stage = root/'raw-archive.json'
        if stage.exists() or stage.is_symlink():
            record = archive.shared._json(archive.shared._read(stage, 1024*1024))
            bundle = retirement.owned(record['archive'], 'full-room-archive-')
            if record['sha256'] != archive.shared._sha(archive.shared._read(bundle/'archive.json', 1024*1024)):
                raise ValueError('saved archive changed')
        else:
            packed = archive.archive(root, baseline, retirement.ROOT, scene_bundle=scene_bundle)
            bundle = Path(packed['directory'])
            archive.save(stage, (json.dumps(dict(archive=str(bundle), sha256=archive.shared._sha(
                archive.shared._read(bundle/'archive.json', 1024*1024))))+'\n').encode())
        retirement.retire(root, baseline, bundle, packing, scene_bundle=scene_bundle)
        retired += 1
    return dict(compacted_phases=len(paths), newly_retired=retired,
                complete_cycle=result.get('complete', False), live_deployment=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('cycle', 'reference', 'packing', 'scene_bundle'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    def deadline(_signal, _frame):
        raise TimeoutError('finite compaction batch exceeded150seconds; preserve evidence')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(150)
    try:
        print(json.dumps(main(args.cycle, args.reference, args.packing, args.scene_bundle)))
    finally:
        signal.alarm(0)
