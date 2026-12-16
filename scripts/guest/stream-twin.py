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
from contextlib import ExitStack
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
from holding_frame import HoldingFrameSource

HALT = threading.Event()
STATES = ('on', 'off', 'unknown', 'unavailable')
FPS = 20
WIDTH, HEIGHT = 2560, 1440


class PacingProbe:
    """Keep only the slowest measured call since the last pacing check.

    This is timing evidence, not attribution of the entire accumulated lag.
    No targets, exception messages, snapshots or credentials are retained.
    """
    PHASES = ('video-prepare', 'video-encode', 'audio-prepare', 'audio-encode',
              'write', 'state-notification')

    def __init__(self, enabled):
        self.enabled = enabled
        self.phase, self.elapsed = 'unmeasured', 0.

    def run(self, phase, function, *args, **kwargs):
        if phase not in self.PHASES:
            raise ValueError('invalid pacing phase')
        if not self.enabled:
            return function(*args, **kwargs)
        started = time.monotonic()
        try:
            return function(*args, **kwargs)
        finally:
            elapsed = max(0., time.monotonic() - started)
            if elapsed > self.elapsed:
                self.phase, self.elapsed = phase, elapsed

    def check(self, lag):
        if lag > 2.:
            print('pacing-failed slowest_phase=' + self.phase
                  + ' phase_ms=' + str(round(self.elapsed * 1000))
                  + ' lag_ms=' + str(round(lag * 1000)), flush=True)
            raise RuntimeError('encoder cannot sustain real time')
        self.phase, self.elapsed = 'unmeasured', 0.


def frame_dimensions(width=None, height=None):
    width = WIDTH if width is None else width
    height = HEIGHT if height is None else height
    if (type(width) is not int or type(height) is not int
            or not 2 <= width <= 2560 or not 2 <= height <= 1440
            or width % 2 or height % 2):
        raise ValueError('bounded even encoder dimensions required')
    return width, height


def load_frames(directory, *, width=None, height=None):
    width, height = frame_dimensions(width, height)
    frames = {}
    for state in STATES:
        path = directory / ('lamp-' + state + '.png')
        with av.open(str(path)) as image:
            video = image.streams.video[0]
            video.codec_context.thread_count = 1
            frame = next(image.decode(video))
            if (frame.width, frame.height) != (width, height):
                raise ValueError('wrong spherical frame dimensions')
            frames[state] = frame.reformat(format='yuv420p')
    return frames


def load_holding_frame(path, *, width=None, height=None):
    width, height = frame_dimensions(width, height)
    with av.open(str(path)) as image:
        video = image.streams.video[0]
        video.codec_context.thread_count = 1
        frame = next(image.decode(video))
        if (frame.width, frame.height) != (width, height):
            raise ValueError('wrong holding frame dimensions')
        return frame.reformat(format='yuv420p')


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
                seconds=None, paced=True, bitrate=5500000, on_state=None,
                holding_frame=None, unavailable_frame=None, frame_source=None,
                width=None, height=None, audio_source=None):
    width, height = frame_dimensions(width, height)
    if not 500000 <= bitrate <= 6000000:
        raise ValueError('invalid video bitrate')
    if frame_source is not None:
        if (assets is not None or snapshot is not None or holding_frame is not None
                or unavailable_frame is not None or not callable(getattr(frame_source, 'frame', None))):
            raise ValueError('whole-room frame source cannot mix with legacy selection')
        frames = None
    else:
        frames = load_frames(assets, width=width, height=height)
    if (holding_frame is None) != (unavailable_frame is None):
        raise ValueError('both holding images required')
    fallback = None
    if holding_frame is not None:
        fallback = HoldingFrameSource(snapshot, frames.__getitem__,
                                     load_holding_frame(holding_frame, width=width, height=height),
                                     load_holding_frame(unavailable_frame, width=width, height=height))
    if audio_source is None:
        packets, begin, span = audio_layout(media)
    elif (audio_source.sample_rate != 48000 or audio_source.frame_samples != 1024
          or type(getattr(audio_source, 'channels', 1)) is not int
          or getattr(audio_source, 'channels', 1) not in (1, 2)
          or audio_source.position != 0 or not callable(getattr(audio_source, 'render', None))):
        raise ValueError('fresh bounded seasonal PCM source required')
    audio_channels = getattr(audio_source, 'channels', 1)
    audio_layout_name = 'stereo' if audio_channels == 2 else 'mono'
    options = ({'tls_verify': '1', 'ca_file': '/etc/ssl/certs/ca-certificates.crt',
                'rw_timeout': '10000000'} if network else {})
    output = av.open(str(target), mode='w', format='flv', options=options,
                     timeout=(10., 10.) if network else None)
    video_index, audio_index, audio_loop = 0, 0, 0
    states = {state: 0 for state in STATES}
    if fallback is not None:
        states['holding'] = 0
    if frame_source is not None:
        states.update(room=0, holding=0, **{'room-updating': 0, 'room-context-updating': 0})
    started = time.monotonic()
    max_lag = 0.
    pacing = PacingProbe(paced)
    last_encoded_state = None
    try:
        video = output.add_stream('libx264', rate=FPS)
        video.width, video.height, video.pix_fmt = width, height, 'yuv420p'
        video.bit_rate, video.time_base = bitrate, Fraction(1, FPS)
        # The full-room renderer and encoder share one CPU. Avoid overlapping
        # x264 workers competing with the native composition workers for quota.
        # Legacy encoding keeps its existing two-thread selection.
        video.codec_context.thread_count = 1 if frame_source is not None else 2
        video.codec_context.time_base = Fraction(1, FPS)
        kbps = bitrate // 1000
        # Full-room native composition shares the existing one-CPU budget with
        # encoding. Keep legacy selection unchanged; the diagnostic whole-room
        # path trades compression efficiency for bounded encoding time. Format,
        # bitrate/VBV, keyframes and the two-second lag guard are unchanged.
        video.options = {'preset': 'ultrafast' if frame_source is not None else 'superfast', 'tune': 'zerolatency',
                         'x264-params': ('bitrate=%d:vbv-maxrate=%d:vbv-bufsize=%d:'
                                         'nal-hrd=cbr:filler=1:keyint=40:min-keyint=40:'
                                         'scenecut=0:bframes=0') % (kbps, kbps, kbps * 2)}
        if audio_source is None:
            with av.open(str(media)) as source:
                # Newer PyAV moved packet-copy templates to a separate method.
                # Keep the existing PyAV 11 guest path without catching real
                # template/codec failures and silently trying another API.
                from_template = getattr(output, 'add_stream_from_template', None)
                if callable(from_template):
                    audio = from_template(source.streams.audio[0])
                else:
                    audio = output.add_stream(template=source.streams.audio[0])
        else:
            # Candidate only: one continuous AAC encoder across mode changes.
            # The deployed entrypoints still select the unchanged packet-copy
            # path until seasonal listening/resource/stream gates are passed.
            audio = output.add_stream('aac', rate=audio_source.sample_rate)
            audio.layout, audio.bit_rate = audio_layout_name, 96000 * audio_channels
            audio.codec_context.thread_count = 1
        # Opening the container does not necessarily finish codec setup or the
        # RTMPS publish handshake: PyAV may defer both until the first mux.
        # Finish that bounded startup before measuring sustained frame pacing.
        output.start_encoding()
        started = time.monotonic()
        while not HALT.is_set() and time.time() < deadline:
            video_time = Fraction(video_index, FPS)
            if audio_source is None:
                raw, pts, dts, duration, base = packets[audio_index]
                audio_time = dts * base - begin + span * audio_loop
            else:
                audio_time = Fraction(audio_source.position, audio_source.sample_rate)
            when = min(video_time, audio_time)
            if seconds is not None and when >= seconds:
                break
            if paced:
                delay = started + float(when) - time.monotonic()
                if delay > 0:
                    HALT.wait(min(delay, max(0., deadline - time.time())))
                max_lag = max(max_lag, time.monotonic() - started - float(when))
                pacing.check(max_lag)
            if HALT.is_set() or time.time() >= deadline:
                break
            if audio_time <= video_time:
                if audio_source is None:
                    packet = av.Packet(raw)
                    shift = span * audio_loop - begin
                    packet.pts, packet.dts = pts + round(shift / base), dts + round(shift / base)
                    # PyAV11 exposes duration read-only; AAC gives FLV duration.
                    packet.time_base, packet.stream = base, audio
                    pacing.run('write', output.mux, packet)
                    audio_index += 1
                    if audio_index == len(packets):
                        audio_index, audio_loop = 0, audio_loop + 1
                else:
                    start = audio_source.position
                    pcm = pacing.run('audio-prepare', audio_source.render)
                    if (pcm.dtype.name != 'int16' or pcm.shape != (1, 1024 * audio_channels)
                            or audio_source.position != start + 1024):
                        raise ValueError('invalid seasonal PCM frame')
                    if HALT.is_set() or time.time() >= deadline:
                        break
                    if paced:
                        max_lag = max(max_lag, time.monotonic() - started - float(audio_time))
                        pacing.check(max_lag)
                    frame = av.AudioFrame.from_ndarray(pcm, format='s16', layout=audio_layout_name)
                    frame.pts, frame.time_base = start, Fraction(1, audio_source.sample_rate)
                    frame.sample_rate = audio_source.sample_rate
                    for packet in pacing.run('audio-encode', audio.encode, frame):
                        pacing.run('write', output.mux, packet)
            else:
                if frame_source is not None:
                    image, state = pacing.run('video-prepare', frame_source.frame, float(video_time))
                    if state not in ('room', 'room-updating', 'room-context-updating', 'holding', 'unavailable'):
                        raise ValueError('invalid whole-room frame status')
                    frame = pacing.run('video-prepare', av.VideoFrame.from_ndarray, image, format='rgb24')
                    if (frame.width, frame.height) != (width, height):
                        raise ValueError('wrong whole-room frame dimensions')
                elif fallback is not None:
                    frame, state = pacing.run('video-prepare', fallback.frame, float(video_time))
                else:
                    state = pacing.run('video-prepare', snapshot, float(video_time))
                    if state not in STATES:
                        state = 'unknown'
                    frame = frames[state]
                # A prepared full-room provider may still fail or overrun its
                # contract. Never encode a late frame after stop/deadline or
                # hide renderer delay behind the earlier pacing check.
                if HALT.is_set() or time.time() >= deadline:
                    break
                if paced:
                    max_lag = max(max_lag, time.monotonic() - started - float(video_time))
                    pacing.check(max_lag)
                frame.pts, frame.time_base = video_index, Fraction(1, FPS)
                for packet in pacing.run('video-encode', video.encode, frame):
                    pacing.run('write', output.mux, packet)
                if state != last_encoded_state:
                    if on_state is not None:
                        pacing.run('state-notification', on_state, state, video_index)
                    last_encoded_state = state
                states[state] += 1
                video_index += 1
        for packet in video.encode():
            output.mux(packet)
        if audio_source is not None:
            for packet in audio.encode():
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
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--assets', type=Path)
    selection.add_argument('--room-config', type=Path)
    parser.add_argument('--native-executable', type=Path)
    parser.add_argument('--everyday-playlist', type=Path)
    parser.add_argument('--christmas-playlist', type=Path)
    parser.add_argument('--mqtt-config', type=Path)
    parser.add_argument('--holding-frame', type=Path)
    parser.add_argument('--unavailable-frame', type=Path)
    parser.add_argument('--width', type=int, default=WIDTH)
    parser.add_argument('--height', type=int, default=HEIGHT)
    parser.add_argument('--test-output', type=Path)
    parser.add_argument('--test-seconds', type=int, default=12)
    parser.add_argument('--unpaced', action='store_true')
    args = parser.parse_args()
    frame_dimensions(args.width, args.height)
    if (args.everyday_playlist is None)!=(args.christmas_playlist is None):
        raise ValueError('both prepared seasonal playlists required')
    if args.everyday_playlist is not None and args.room_config is None:
        raise ValueError('prepared playlists require the offline native room path')
    if args.room_config is not None:
        if (args.test_output is None or args.mqtt_config is not None or args.unpaced
                or args.native_executable is None or not args.native_executable.is_absolute()
                or (args.width,args.height)!=(1920,1080)
                or args.holding_frame is None or args.unavailable_frame is None):
            raise ValueError('native room path requires explicit paced offline1080p test and holding images')
    elif args.native_executable is not None:
        raise ValueError('native executable requires explicit room configuration')
    if (args.holding_frame is None) != (args.unavailable_frame is None):
        raise ValueError('both holding images required')
    av.logging.set_level(-8)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: HALT.set())
    if args.test_output is not None:
        if args.mqtt_config is not None or not 4 <= args.test_seconds <= 60 or args.test_output.exists():
            raise ValueError('invalid offline test')
        if args.room_config is not None:
            from room_native_config import load_offline_runtime, OfflineRoomObserver
            from room_stream_session import RoomStreamSession
            runtime, initial = load_offline_runtime(args.room_config,
                native_executable=args.native_executable,max_asset_bytes=256*1024*1024)
            with runtime,ExitStack() as audio_cleanup:
                everyday=christmas=None
                has_player=getattr(runtime,'has_prepared_player',getattr(runtime,'player',None) is not None)
                if has_player and args.everyday_playlist is None:
                    raise ValueError('prepared player requires produced seasonal playlist audio')
                if args.everyday_playlist is not None:
                    from room_animation_assets import _json,_read
                    from room_playlist_audio import PlaylistAudioSource
                    sources=[]
                    for directory in (args.everyday_playlist,args.christmas_playlist):
                        if directory.is_symlink():raise ValueError('playlist directory symlink refused')
                        manifest=_json(_read(directory/'playlist.json',256*1024*1024))
                        source=PlaylistAudioSource(directory/'playlist.wav',manifest)
                        audio_cleanup.callback(source.close)
                        sources.append(source)
                    everyday,christmas=sources
                observed = time.time()*1000
                runtime.prime(initial,observed,0.,timeout=10.)
                session = RoomStreamSession(OfflineRoomObserver(initial),runtime,
                    load_holding_frame(args.holding_frame,width=args.width,height=args.height).to_ndarray(format='rgb24'),
                    load_holding_frame(args.unavailable_frame,width=args.width,height=args.height).to_ndarray(format='rgb24'),
                    everyday=everyday,christmas=christmas,
                    render_with_playback=runtime.render_with_playback if has_player else None)
                result = session.run(sys.modules[__name__],args.media,args.test_output,
                    time.time()+120,seconds=args.test_seconds)
            print(json.dumps(result),flush=True)
            if result['video_frames'] != args.test_seconds*FPS:
                raise RuntimeError('incomplete finite native room encode')
            return
        result = encode_twin(args.media, args.assets, args.test_output, time.time() + 120,
                             lambda t: STATES[int(t / 3) % 4], seconds=args.test_seconds,
                             paced=not args.unpaced, holding_frame=args.holding_frame,
                             unavailable_frame=args.unavailable_frame,
                             width=args.width, height=args.height)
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
                    holding_frame=args.holding_frame, unavailable_frame=args.unavailable_frame,
                    width=args.width, height=args.height,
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
