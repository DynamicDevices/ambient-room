#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Recover one committed monitor archive and compare its full-scene heldouts.

No capture, waiting, retries or runtime admission. Temporary restored copies are
owned by this invocation; original archive and baseline are never removed.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import signal
import tempfile


spec = importlib.util.spec_from_file_location('archive_bridge_comparison',
    Path(__file__).with_name('check-room-monitor-heldout-bridge.py'))
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)
archive = comparison.load('archive_bridge_restore', 'room-monitor-capture-archive.py')


def compare_archive(root, baseline, printing, source, phase, output, *, archive_sha256, capture_sha256):
    root, baseline, printing, source, output = map(Path, (root, baseline, printing, source, output))
    for path in (root, baseline, printing):
        if path.is_symlink() or not path.is_dir():
            raise ValueError('original plain input directories required')
    if not shutil.rmtree.avoids_symlink_attacks:
        raise ValueError('descriptor-safe temporary cleanup required')
    if (not archive._digest(archive_sha256) or not archive._digest(capture_sha256)
            or type(phase) is not int or not 0 <= phase < 320):
        raise ValueError('exact committed archive/capture hashes and phase required')
    for path in (root, baseline, printing):
        if output.resolve().is_relative_to(path.resolve(strict=True)):
            raise ValueError('report must not modify an original input directory')
    raw = archive._read(root / 'archive.json', 1024 * 1024)
    header_raw, header = archive.header_at(root)
    manifest = archive._json(raw)
    if (archive._sha(raw) != archive_sha256 or archive._sha(header_raw) != capture_sha256
            or manifest.get('capture_sha256') != capture_sha256
            or header.get('seconds') != phase / 20):
        raise ValueError('committed archive/header/pose identity changed')
    # Each invocation owns exactly one newly-created staging directory. The
    # descriptor-safe context manager also handles partial restoration failure.
    with tempfile.TemporaryDirectory(prefix='monitor-bridge-stage-', dir=output.parent) as stage_name:
        stage = Path(stage_name)
        recovered = archive.restore(root, baseline, stage)
        restored = Path(recovered['directory'])
        if (restored.is_symlink() or restored.parent != stage or not restored.is_dir()
                or not restored.name.startswith('monitor-restored-')
                or recovered['restored_sha256'] != capture_sha256):
            raise ValueError('only exact invocation-owned restored capture may be consumed')
        numerical_path = stage / 'comparison.json'
        result = comparison.compare(printing, restored, source, phase, numerical_path)
        numerical_raw = archive._read(numerical_path, 64 * 1024)
        numerical = archive._json(numerical_raw)
        if (numerical.get('music_capture_sha256') != capture_sha256
                or numerical.get('phase_index') != phase):
            raise ValueError('comparison did not bind the committed capture and phase')
        if (archive._read(root / 'archive.json', 1024 * 1024) != raw
                or archive._read(root / 'capture.json', archive.MAX_HEADER) != header_raw):
            raise ValueError('original archive changed during comparison')
        report = dict(schema=1, kind='ambient-room-archived-monitor-context-comparison',
                      synthetic_fixture=True, archive_sha256=archive_sha256,
                      capture_sha256=capture_sha256, comparison_sha256=archive._sha(numerical_raw),
                      checker_sha256=comparison.monitor.source_digest(Path(__file__)),
                      restore_helper_sha256=comparison.monitor.source_digest(Path(archive.__file__)),
                      restored_files=recovered['files'], comparison=numerical,
                      runtime_admission=False, continuous_cycle_qualified=False, live_acceptance=False,
                      credit='h/t Hans Scharler — CheerLights Live / Dial-Up Dusk')
        # Publish only after the actual owned temporary cleanup succeeds.
    with output.open('x') as stream:
        json.dump(report, stream, indent=2)
    return {**result, 'report': str(output), 'restored_files_removed': recovered['files'],
            'original_archive_preserved': True, 'baseline_preserved': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'baseline', 'printing', 'source', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--phase', type=int, required=True)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--capture-sha256', required=True)
    args = parser.parse_args()
    def deadline(*_):
        raise TimeoutError('archive and context comparison exceeded180seconds')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    try:
        result = compare_archive(args.archive, args.baseline, args.printing, args.source,
            args.phase, args.output, archive_sha256=args.archive_sha256, capture_sha256=args.capture_sha256)
        print(json.dumps(result), flush=True)
        if result['outside_linear_changes'] or result['outside_display_changes'] or not result['monitor_content_changed']:
            raise SystemExit(1)
    finally:
        signal.alarm(0)
