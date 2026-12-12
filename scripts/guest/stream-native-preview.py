#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""Explicit synthetic Rust preview, not a Home Assistant observation publisher.

Generate a new scenario sample for each frame. Never pass real observations to
this generator: real MQTT records must retain their original source lifetime.
The original offline configuration/observer and all native guards are unchanged.
"""
import argparse
import copy
import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import sys
import time


class PreviewScenario:
    def __init__(self, values, *, now=lambda: round(time.time()*1000)):
        # Reject snapshots, including any supplied freshness, rather than
        # accidentally renewing a cached household observation.
        allowed = {'schema', 'channel', 'source', 'value', 'unit', 'progress'}
        if (type(values) is not list or len(values) != 18
                or any(type(row) is not dict or set(row)-allowed for row in values)):
            raise ValueError('explicit18-value synthetic scenario required')
        self.values, self.now = copy.deepcopy(values), now
        self.started = self.closed = False

    def start(self):
        if self.started or self.closed:
            raise ValueError('scenario lifecycle cannot restart')
        self.started = True

    def snapshot(self):
        if not self.started or self.closed:
            return {'schema': 1, 'records': []}
        from room_state import MAX_AGE, record, VALUES
        instant = self.now()
        if type(instant) is not int:
            raise ValueError('integer synthetic clock required')
        stamp = datetime.datetime.fromtimestamp(instant/1000, datetime.timezone.utc).isoformat(
            timespec='milliseconds').replace('+00:00', 'Z')
        rows = [record({**row, 'observed_at': stamp,
                        'expires_at': instant+MAX_AGE}, instant) for row in self.values]
        if any(row is None for row in rows) or {row['channel'] for row in rows} != set(VALUES):
            raise ValueError('all18 unique typed synthetic samples required')
        return {'schema': 1, 'records': rows}

    def close(self):
        self.closed = True


def load_writer(root):
    spec = importlib.util.spec_from_file_location('native_preview_writer', root/'stream-twin.py')
    writer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(writer)
    return writer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--media', type=Path, required=True)
    parser.add_argument('--holding-frame', type=Path, required=True)
    parser.add_argument('--unavailable-frame', type=Path, required=True)
    parser.add_argument('--synthetic-preview', action='store_true', required=True)
    parser.add_argument('--test-output', type=Path)
    parser.add_argument('--test-seconds', type=int, default=60)
    args = parser.parse_args()
    root = args.runtime_root
    if not root.is_absolute() or root.is_symlink() or root.resolve() != root:
        raise ValueError('explicit immutable native runtime required')
    if (args.test_output is not None and (args.test_output.exists()
            or not args.test_output.is_absolute() or not 4 <= args.test_seconds <= 60)):
        raise ValueError('new bounded offline output required')
    if args.test_output is not None and 'CREDENTIALS_DIRECTORY' in os.environ:
        raise ValueError('offline test cannot receive credentials')
    live = args.test_output is None
    if live:
        # Suppress libav exception text before credential-bearing output exists.
        with open(os.devnull, 'w') as sink:
            os.dup2(sink.fileno(), 2)
        if (os.getuid(), os.getgid()) != (999, 990):
            raise ValueError('dedicated ambient identity required')
        stop = datetime.datetime.fromisoformat(os.environ['STOP_AT'].replace('Z', '+00:00'))
        if stop.tzinfo is None or stop.timestamp() <= time.time():
            raise ValueError('unexpired explicit deadline required')
        deadline = stop.timestamp()
    else:
        deadline = time.time()+85
    sys.path.insert(0, str(root))
    from room_native_config import load_offline_runtime
    from room_stream_session import RoomStreamSession
    from room_preview_pipeline import PreviewFramePipeline
    writer = load_writer(root)
    writer.av.logging.set_level(-8)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: writer.HALT.set())
    runtime, initial = load_offline_runtime(root/'runtime.json',
        native_executable=root/'ambient-room-compositor', max_asset_bytes=256*1024*1024-1920*1080*3)
    with runtime:
        if getattr(runtime, 'has_prepared_player', False) or getattr(runtime, 'player', None):
            raise ValueError('basic preview excludes unfinished player')
        scenario = PreviewScenario(json.loads((root/'runtime.json').read_text())['values'])
        image = runtime.prime(initial, time.time()*1000, 0., timeout=10.)
        reconnecting = writer.load_holding_frame(args.holding_frame, width=1920, height=1080).to_ndarray(format='rgb24')
        unavailable = writer.load_holding_frame(args.unavailable_frame, width=1920, height=1080).to_ndarray(format='rgb24')
        with PreviewFramePipeline(runtime, scenario.snapshot, initial, image, synthetic_preview=True) as pipeline:
            session = RoomStreamSession(scenario, pipeline, reconnecting, unavailable)
            if live:
                key = (Path(os.environ['CREDENTIALS_DIRECTORY'])/'stream-key').read_text().strip()
                if not re.fullmatch(r'[A-Za-z0-9_-]{10,256}', key):
                    raise ValueError('invalid stream credential')
                target = 'rtmps://a.rtmps.youtube.com:443/live2/'+key
                key = None
            else:
                target = args.test_output
            print('native-preview-starting synthetic=true', flush=True)
            result = session.run(writer, args.media, target, deadline, network=live,
                seconds=None if live else args.test_seconds)
        print(json.dumps({'synthetic_preview': True, 'writer': result}), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        # Never release libav target/exception text or credential-bearing args.
        print('native-preview-failed class='+type(error).__name__, flush=True)
        raise SystemExit(1)
