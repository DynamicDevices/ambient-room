#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""1080p recovery entrypoint for the existing four 1440p lamp compositions.

Use a separate reviewed deployment directory containing stream-twin.py and
holding_frame.py. This entrypoint neither installs nor starts a service. It
keeps the original source images intact and resizes each once before encoding.
"""
import importlib.util
from pathlib import Path
import sys

SIZE = (1920, 1080)
SOURCE_SIZE = (2560, 1440)


def configure_encoder(twin):
    twin.WIDTH, twin.HEIGHT = SIZE

    def load_frames(directory, *, width=None, height=None):
        if twin.frame_dimensions(width, height) != SIZE:
            raise ValueError('recovery entrypoint requires 1920x1080')
        frames = {}
        for state in twin.STATES:
            with twin.av.open(str(Path(directory) / ('lamp-' + state + '.png'))) as image:
                video = image.streams.video[0]
                video.codec_context.thread_count = 1
                frame = next(image.decode(video))
                if (frame.width, frame.height) != SOURCE_SIZE:
                    raise ValueError('unexpected qualified baseline dimensions')
                frames[state] = frame.reformat(width=SIZE[0], height=SIZE[1],
                                              format='yuv420p')
        return frames

    twin.load_frames = load_frames
    return twin


def load_encoder():
    source = Path(__file__).with_name('stream-twin.py')
    spec = importlib.util.spec_from_file_location('ambient_recovery_writer', source)
    twin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(twin)
    return configure_encoder(twin)


def main():
    try:
        # Refuse accidental fallback to the no-holding legacy mode. Leave
        # parsing, pair validation and all credential/deadline guards to the
        # shared writer; both argparse spelling forms are accepted here.
        for flag in ('--holding-frame', '--unavailable-frame'):
            if not any(arg == flag or arg.startswith(flag + '=') for arg in sys.argv[1:]):
                raise ValueError('both recovery images required')
        load_encoder().main()
    except Exception as error:
        # AV exceptions may contain an in-memory stream URL. Never print the
        # message, traceback, arguments or credential contents.
        category = ('realtime-lag' if isinstance(error, RuntimeError)
                    and error.args == ('encoder cannot sustain real time',)
                    else 'other')
        print('recovery-failed class=' + type(error).__name__
              + ' category=' + category, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
