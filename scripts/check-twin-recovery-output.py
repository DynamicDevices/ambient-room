#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Read-only acceptance checks for the existing finite twelve-second twin test.

Run only against an already produced local output and its original AAC source.
Does not start an encoder, service, network connection or household operation.
It proves codecs/timing/packet preservation, not audible music or live recovery.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def regular(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('local regular media file required')
    return path


def validate_format(summary):
    if (summary['video_codec'] != 'h264'
            or summary['size'] != [1920, 1080]
            or summary['audio_codec'] != 'aac'
            or summary['audio_rate'] != 48000
            or summary['audio_channels'] != 1):
        raise ValueError('finite recovery media format failed')


def validate(summary):
    validate_format(summary)
    expected = {'on': 60, 'off': 60, 'unknown': 60, 'unavailable': 60, 'holding': 0}
    if (summary['compositions'] != expected
            or summary['video_frames'] != 240
            or summary['video_timing_exact'] is not True
            or summary['audio_timing_continuous'] is not True
            or summary['aac_packet_bytes_preserved'] is not True
            or summary['audio_nonzero'] is not True
            or summary['audio_duration_sufficient'] is not True):
        raise ValueError('finite recovery media acceptance failed')


def inspect(output, media, encoder_report):
    import av
    output, media = regular(output), regular(media)
    original, source_bytes = [], 0
    begin = end = None
    with av.open(str(media)) as source:
        streams = list(source.streams.audio)
        if len(streams) != 1 or streams[0].codec_context.name != 'aac':
            raise ValueError('one original AAC stream required')
        for packet in source.demux(streams[0]):
            if packet.dts is not None and packet.pts is not None and packet.size:
                # Match the writer's existing 4MiB/120s AAC source contract.
                source_bytes += packet.size
                if source_bytes > 4 * 1024 * 1024 or not packet.duration or packet.duration <= 0:
                    raise ValueError('original AAC exceeds writer contract')
                start = packet.dts * packet.time_base
                finish = (packet.dts + packet.duration) * packet.time_base
                begin = start if begin is None else min(begin, start)
                end = finish if end is None else max(end, finish)
                if end - begin > 120:
                    raise ValueError('original AAC exceeds writer duration')
                original.append(hashlib.sha256(bytes(packet)).digest())
    if not original:
        raise ValueError('nonempty original AAC required')
    video_pts, audio_pts, encoded_audio = [], [], []
    samples, audio_nonzero = 0, False
    with av.open(str(output)) as encoded:
        if len(encoded.streams) != 2 or len(encoded.streams.video) != 1 or len(encoded.streams.audio) != 1:
            raise ValueError('one video and one audio stream required')
        video, audio = encoded.streams.video[0], encoded.streams.audio[0]
        for stream in (video, audio):
            stream.codec_context.thread_count = 1
        summary = {'video_codec': video.codec_context.name,
                   'size': [video.codec_context.width, video.codec_context.height],
                   'audio_codec': audio.codec_context.name,
                   'audio_rate': audio.codec_context.sample_rate,
                   'audio_channels': audio.codec_context.channels}
        validate_format(summary)  # Reject incompatible geometry before decoding.
        for packet in encoded.demux():
            if packet.stream.type == 'audio' and packet.dts is not None and packet.size:
                encoded_audio.append(hashlib.sha256(bytes(packet)).digest())
                audio_pts.append(packet.dts * packet.time_base)
            for frame in packet.decode():
                if packet.stream.type == 'video':
                    if (frame.width, frame.height) != (1920, 1080) or frame.pts is None:
                        raise ValueError('decoded video geometry/time required')
                    video_pts.append(frame.pts * frame.time_base)
                    if len(video_pts) > 240:
                        raise ValueError('output exceeds finite video trial')
                else:
                    samples += frame.samples
                    # The exact12s test can include at most one1024-sample AAC
                    # packet beyond12s. This is not a general media-file checker.
                    if samples > 12 * 48000 + 1024:
                        raise ValueError('output exceeds finite audio trial')
                    if not audio_nonzero:
                        audio_nonzero = bool(frame.to_ndarray().any())
    summary.update(
        compositions=encoder_report['compositions'], video_frames=len(video_pts),
        video_timing_exact=video_pts == [Fraction(i, 20) for i in range(240)],
        audio_timing_continuous=(bool(audio_pts) and audio_pts[0] == 0
            and all(0 < b-a <= Fraction(32, 1000) for a, b in zip(audio_pts, audio_pts[1:]))
            and audio_pts[-1] >= Fraction(119, 10)),
        aac_packet_bytes_preserved=(bool(encoded_audio) and all(
            value == original[i % len(original)] for i, value in enumerate(encoded_audio))),
        audio_nonzero=audio_nonzero,
        audio_duration_sufficient=samples >= 48000 * Fraction(119, 10))
    validate(summary)
    summary.update(schema=1, pyav=av.__version__, encoded_audio_packets=len(encoded_audio),
                   listener_acceptance=False, live_acceptance=False,
                   decoder_check_only=True)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('media', type=Path)
    parser.add_argument('encoder_report', type=Path)
    args = parser.parse_args()
    report = json.loads(regular(args.encoder_report).read_text())
    print(json.dumps(inspect(args.output, args.media, report)))
