#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""State-responsive spherical frames with continuous encoding and original AAC.

Four matching camera/lighting captures are the background plus lamp/light-spill
layers flattened offline. Choose the current complete composition every frame;
do not remux a static loop or interpolate a stale observation into a fresh off.
No browser, household API token or device-control operation runs in this guest.
"""
import argparse
import datetime
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import signal
import sys
import threading
import time

import av

HALT = threading.Event()
STATES = ('on', 'off', 'unknown', 'unavailable')
FPS = 20
WIDTH, HEIGHT = 2560, 1440


def load_frames(directory):
    frames = {}
    for state in STATES:
        path = directory / ('lamp-' + state + '.png')
        with av.open(str(path)) as image:
            video = image.streams.video[0]
            video.codec_context.thread_count = 1
            frame = next(image.decode(video))
            if frame.width != WIDTH or frame.height != HEIGHT:
                raise ValueError('wrong spherical frame dimensions')
            frames[state] = frame.reformat(format='yuv420p')
    return frames


def audio_layout(media):
    packets = []
    with av.open(str(media)) as source:
        streams = list(source.streams.audio)
        if len(streams) != 1 or streams[0].codec_context.name != 'aac':
            raise ValueError('one original AAC track required')
        for packet in source.demux(streams[0]):
            if packet.dts is None or packet.pts is None or not packet.size:
                continue
            if not packet.duration or packet.duration <= 0:
                raise ValueError('audio packet duration required')
            packets.append((bytes(packet), packet.pts, packet.dts, packet.duration, packet.time_base))
    if not packets or sum(len(p[0]) for p in packets) > 4 * 1024 * 1024:
        raise ValueError('invalid original audio loop')
    begin = min(p[2] * p[4] for p in packets)
    span = max((p[2] + p[3]) * p[4] for p in packets) - begin
    if not 1 <= span <= 120:
        raise ValueError('invalid original audio duration')
    return packets, begin, span


def encode_twin(media, assets, target, deadline, snapshot, *, network=False,
                seconds=None, paced=True, bitrate=5500000, on_state=None):
    if not 500000 <= bitrate <= 6000000:
        raise ValueError('invalid video bitrate')
    frames = load_frames(assets)
    packets, begin, span = audio_layout(media)
    options = ({'tls_verify': '1', 'ca_file': '/etc/ssl/certs/ca-certificates.crt',
                'rw_timeout': '10000000'} if network else {})
    output = av.open(str(target), mode='w', format='flv', options=options,
                     timeout=(10., 10.) if network else None)
    video_index, audio_index, audio_loop = 0, 0, 0
    states = {state: 0 for state in STATES}
    started = time.monotonic()
    max_lag = 0.
    last_encoded_state = None
    try:
        video = output.add_stream('libx264', rate=FPS)
        video.width, video.height, video.pix_fmt = WIDTH, HEIGHT, 'yuv420p'
        video.bit_rate, video.time_base = bitrate, Fraction(1, FPS)
        video.codec_context.thread_count = 2
        video.codec_context.time_base = Fraction(1, FPS)
        kbps = bitrate // 1000
        video.options = {'preset': 'veryfast', 'tune': 'zerolatency',
                         'x264-params': ('bitrate=%d:vbv-maxrate=%d:vbv-bufsize=%d:'
                                         'nal-hrd=cbr:filler=1:keyint=40:min-keyint=40:'
                                         'scenecut=0:bframes=0') % (kbps, kbps, kbps * 2)}
        with av.open(str(media)) as source:
            audio = output.add_stream(template=source.streams.audio[0])
        # Opening the container does not necessarily finish codec setup or the
        # RTMPS publish handshake: PyAV may defer both until the first mux.
        # Finish that bounded startup before measuring sustained frame pacing.
        output.start_encoding()
        started = time.monotonic()
        while not HALT.is_set() and time.time() < deadline:
            video_time = Fraction(video_index, FPS)
            raw, pts, dts, duration, base = packets[audio_index]
            audio_time = dts * base - begin + span * audio_loop
            when = min(video_time, audio_time)
            if seconds is not None and when >= seconds:
                break
            if paced:
                delay = started + float(when) - time.monotonic()
                if delay > 0:
                    HALT.wait(min(delay, max(0., deadline - time.time())))
                max_lag = max(max_lag, time.monotonic() - started - float(when))
                if max_lag > 2.:
                    raise RuntimeError('encoder cannot sustain real time')
            if HALT.is_set() or time.time() >= deadline:
                break
            if audio_time <= video_time:
                packet = av.Packet(raw)
                shift = span * audio_loop - begin
                packet.pts, packet.dts = pts + round(shift / base), dts + round(shift / base)
                # PyAV 11 exposes duration read-only. FLV stores AAC timestamps;
                # duration is inferred from the unchanged AAC frame itself.
                packet.time_base, packet.stream = base, audio
                output.mux(packet)
                audio_index += 1
                if audio_index == len(packets):
                    audio_index, audio_loop = 0, audio_loop + 1
            else:
                state = snapshot(float(video_time))
                if state not in STATES:
                    state = 'unknown'
                frame = frames[state]
                frame.pts, frame.time_base = video_index, Fraction(1, FPS)
                for packet in video.encode(frame):
                    output.mux(packet)
                if state != last_encoded_state:
                    if on_state is not None:
                        on_state(state, video_index)
                    last_encoded_state = state
                states[state] += 1
                video_index += 1
        for packet in video.encode():
            output.mux(packet)
    finally:
        output.close()
    wall = time.monotonic() - started
    return dict(video_frames=video_index, wall_seconds=round(wall, 3),
                fps=round(video_index / max(.001, wall), 2),
                max_lag_seconds=round(max_lag, 3), compositions=states)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--media', type=Path, required=True)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--mqtt-config', type=Path)
    parser.add_argument('--test-output', type=Path)
    parser.add_argument('--test-seconds', type=int, default=12)
    parser.add_argument('--unpaced', action='store_true')
    args = parser.parse_args()
    av.logging.set_level(-8)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: HALT.set())
    if args.test_output is not None:
        if args.mqtt_config is not None or not 4 <= args.test_seconds <= 60 or args.test_output.exists():
            raise ValueError('invalid offline test')
        result = encode_twin(args.media, args.assets, args.test_output, time.time() + 120,
                             lambda t: STATES[int(t / 3) % 4], seconds=args.test_seconds,
                             paced=not args.unpaced)
        print(json.dumps(result), flush=True)
        if result['video_frames'] != args.test_seconds * FPS:
            raise RuntimeError('incomplete finite encode')
        return
    if args.mqtt_config is None or args.unpaced:
        raise ValueError('live MQTT configuration required')
    config = json.loads(args.mqtt_config.read_text())
    if set(config) not in ({'host', 'username', 'topic'}, {'host', 'username', 'topic', 'ca_file'}):
        raise ValueError('invalid MQTT configuration')
    expiry = datetime.datetime.fromisoformat(os.environ['STOP_AT'].replace('Z', '+00:00'))
    if expiry.tzinfo is None or expiry.timestamp() <= time.time():
        raise ValueError('invalid deadline')
    credentials = Path(os.environ['CREDENTIALS_DIRECTORY'])
    key = (credentials / 'stream-key').read_text().strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{10,256}', key):
        raise ValueError('invalid stream credential')
    password = (credentials / 'mqtt-password').read_text().strip()
    with open(os.devnull, 'w') as sink:
        os.dup2(sink.fileno(), 2)
    from lamp_mqtt import LampSubscriber
    subscriber = LampSubscriber(**config, password=password)
    password = None
    try:
        subscriber.start()
        print('twin-encoder-starting', flush=True)
        encode_twin(args.media, args.assets, 'rtmps://a.rtmps.youtube.com:443/live2/' + key,
                    expiry.timestamp(), lambda _: subscriber.snapshot(), network=True,
                    on_state=lambda state, frame: print('twin-frame-state state=' + state
                        + ' frame=' + str(frame), flush=True))
    finally:
        subscriber.close()
    print('twin-encoder-stopped', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        if '--test-output' in sys.argv:
            # The offline branch cannot load credentials or open a network sink.
            import traceback
            traceback.print_exc()
        # AV error strings can include the complete destination URL. Release
        # only a class and our own fixed error category, never str(error).
        category = ('realtime-lag' if isinstance(error, RuntimeError)
                    and error.args == ('encoder cannot sustain real time',) else 'other')
        print('twin-encoder-failed class=' + type(error).__name__ + ' category=' + category,
              flush=True)
        raise SystemExit(1)
