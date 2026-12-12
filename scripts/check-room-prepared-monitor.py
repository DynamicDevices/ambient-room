#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Finite prepared-byte native reference check, not complete-room acceptance."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import signal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('--native', type=Path, required=True)
    args = parser.parse_args()
    checker = Path(__file__).with_name('check-room-monitor-sampling.py')
    spec = importlib.util.spec_from_file_location('prepared_monitor_check', checker)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = json.loads((args.capture / 'sampling.json').read_text())
    if manifest.get('artwork_origin') != 'original-source-prepared-bytes':
        raise ValueError('original prepared-byte reference required')
    # Same finite containment as the earlier local monitor qualifier.
    signal.alarm(180)
    results = []
    report = {'complete': False, 'capture': str(args.capture.resolve()), 'results': results,
              'scene_sha256': manifest['scene_sha256'],
              'checker_sha256': hashlib.sha256(checker.read_bytes()).hexdigest(),
              'native_sha256': hashlib.sha256(args.native.read_bytes()).hexdigest(),
              'monitor_reference_qualified': False, 'full_room_qualified': False,
              'encoder_qualified': False, 'live_acceptance': False}
    with args.report.open('x') as output:
        try:
            for kind in ('player', 'player-held'):
                result = module.check(args.capture, kind, native_executable=args.native)
                results.append(result)
                row = next(row for row in result['results'] if row['method'] == result['sampler_method'])
                print(json.dumps({'phase': 'prepared-monitor-measured', 'kind': kind,
                                  'original_bytes_verified': result['original_bytes_verified'],
                                  'maximum_display_error': row['spherical']['max_display_error']}), flush=True)
            report['complete'] = True
            report['monitor_reference_qualified'] = all(
                result['scene_sha256'] == report['scene_sha256'] and result['original_bytes_verified'] is True
                and result['reusable_sampler_matches'] is True and result['bounded_screen_matches'] is True
                and next(row for row in result['results'] if row['method'] == result['sampler_method'])['spherical']['max_display_error'] <= 1
                for result in results)
        except Exception as error:
            report['error'] = str(error)[:1000]
            raise
        finally:
            json.dump(report, output, indent=2)
            signal.alarm(0)
    print(json.dumps({'report': str(args.report), 'complete': report['complete'],
                      'monitor_reference_qualified': report['monitor_reference_qualified']}), flush=True)
    if not report['monitor_reference_qualified']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
