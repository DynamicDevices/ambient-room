#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""Isolated 1080p trial using the unchanged, qualified twin compositor.

Resize all four complete spherical compositions identically, once at startup.
Keep the main stream, source captures and original AAC untouched.
"""
import importlib.util
from pathlib import Path
import sys

BASELINE = Path('/opt/ambient-room/twin-lamp-observed-v5')
sys.path.insert(0, str(BASELINE))
spec = importlib.util.spec_from_file_location('ambient_trial_baseline',
                                            BASELINE / 'stream-twin.py')
twin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(twin)
twin.WIDTH, twin.HEIGHT = 1920, 1080


def load_frames(directory):
    frames = {}
    for state in twin.STATES:
        with twin.av.open(str(directory / ('lamp-' + state + '.png'))) as image:
            video = image.streams.video[0]
            video.codec_context.thread_count = 1
            frame = next(image.decode(video))
            if (frame.width, frame.height) != (2560, 1440):
                raise ValueError('unexpected qualified source dimensions')
            frames[state] = frame.reformat(width=1920, height=1080,
                                          format='yuv420p')
    return frames


twin.load_frames = load_frames

if __name__ == '__main__':
    try:
        twin.main()
    except Exception as error:
        # Never release AV errors containing an in-memory stream URL/key.
        category = ('realtime-lag' if isinstance(error, RuntimeError)
                    and error.args == ('encoder cannot sustain real time',)
                    else 'other')
        print('ultra-trial-failed class=' + type(error).__name__
              + ' category=' + category, flush=True)
        raise SystemExit(1)
