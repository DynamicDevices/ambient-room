#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite decode evidence for the synthetic four-state encoder test, not live HA."""
import argparse
import hashlib
import json
from pathlib import Path

import av
import numpy as np

STATES = ('on', 'off', 'unknown', 'unavailable')


def load_rgb(path):
    with av.open(str(path)) as image:
        image.streams.video[0].codec_context.thread_count = 1
        return next(image.decode(video=0)).to_ndarray(format='rgb24').astype(np.int16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--original-media', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=24)
    args = parser.parse_args()
    pictures = {state: load_rgb(args.assets / ('lamp-' + state + '.png')) for state in STATES}
    # Compare where compositions actually differ, including the small status
    # label. Whole-frame averages could hide a lamp that never changes.
    stack = np.stack(list(pictures.values()))
    mask = np.max(stack.max(axis=0) - stack.min(axis=0), axis=2) > 12
    if np.count_nonzero(mask) < 100:
        raise ValueError('state captures do not have a meaningful visual difference')
    expected = {state: pixels[mask] for state, pixels in pictures.items()}
    del pictures, stack
    with av.open(str(args.original_media)) as original:
        original_audio = [hashlib.sha256(bytes(packet)).hexdigest()
                          for packet in original.demux(audio=0) if packet.dts is not None and packet.size]
    hashes, last, frames, samples = [], {}, 0, []
    encoded_video_bytes = 0
    with av.open(str(args.output)) as encoded:
        video, audio = encoded.streams.video[0], encoded.streams.audio[0]
        assert (video.width, video.height, video.average_rate) == (2560, 1440, 20)
        assert video.codec_context.name == 'h264' and audio.codec_context.name == 'aac'
        video.codec_context.thread_count = 2
        for packet in encoded.demux():
            if packet.dts is not None and packet.size:
                previous = last.get(packet.stream.index)
                assert previous is None or packet.dts > previous, 'timestamp went backwards'
                last[packet.stream.index] = packet.dts
                if packet.stream.type == 'audio':
                    hashes.append(hashlib.sha256(bytes(packet)).hexdigest())
                else:
                    encoded_video_bytes += packet.size
            if packet.stream.type != 'video':
                continue
            for frame in packet.decode():
                second = float(frame.pts * frame.time_base)
                if frames % 60 == 20:
                    pixels = frame.to_ndarray(format='rgb24').astype(np.int16)[mask]
                    errors = {state: float(np.mean(np.abs(pixels - candidate))) for state, candidate in expected.items()}
                    target = STATES[int(second / 3) % 4]
                    observed = min(errors, key=errors.get)
                    assert observed == target, 'decoded state differs from selected composition'
                    samples.append({'second': round(second, 2), 'state': observed})
                frames += 1
    assert frames == args.seconds * 20, 'wrong output frame count'
    assert hashes and all(value == original_audio[i % len(original_audio)] for i, value in enumerate(hashes)), 'AAC changed'
    assert len(samples) == args.seconds // 3
    assert encoded_video_bytes * 8 / args.seconds <= 6000000, 'measured video bitrate exceeds approved ceiling'
    print(json.dumps({'decoded_frames': frames, 'samples': samples, 'original_aac_packets_unchanged': True,
                      'video_bits_per_second': round(encoded_video_bytes * 8 / args.seconds),
                      'monotonic_packet_timestamps': True}))


if __name__ == '__main__':
    main()
