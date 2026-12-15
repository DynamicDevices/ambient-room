#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Short real native/player/PCM/encoder/decode test BEFORE an expensive sweep.

Uses the existing offline native entrypoint and all its admission/lag guards.
Prior qualified assets may exercise candidate code as a labelled integration
baseline, never as acceptance of a changed scene. No runtime gate is relaxed.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

GUEST = Path(__file__).parent/'guest'


def require(value, message):
    if not value:
        raise ValueError(message)


def decode(path, seconds):
    import av
    import numpy as np
    hashes, video_times, audio_times, samples, peaks = set(), [], [], 0, np.zeros(2)
    with av.open(str(path)) as media:
        require(len(media.streams.video) == len(media.streams.audio) == 1, 'one video and audio stream required')
        video, audio = media.streams.video[0], media.streams.audio[0]
        require(video.codec_context.name == 'h264' and (video.codec_context.width,video.codec_context.height) == (1920,1080), 'real1080p H264 required')
        require(audio.codec_context.name == 'aac' and len(audio.codec_context.layout.channels) == 2, 'stereo AAC required')
        for packet in media.demux():
            for frame in packet.decode():
                instant = float(frame.pts*frame.time_base)
                if packet.stream.type == 'video':
                    pixels = frame.to_ndarray(format='rgb24')
                    require(np.any(pixels), 'decoded black frame')
                    hashes.add(hashlib.sha256(pixels.tobytes()).hexdigest())
                    video_times.append(instant)
                else:
                    pcm = frame.to_ndarray()
                    require(pcm.shape[0] == 2 and np.isfinite(pcm).all(), 'decoded finite stereo PCM required')
                    peaks = np.maximum(peaks,np.max(np.abs(pcm),axis=1))
                    audio_times.append(instant)
                    samples += frame.samples
    require(len(video_times) == seconds*20 and len(hashes) > 1, 'all moving20Hz video frames must decode')
    require(all(abs(t-(video_times[0]+i/20)) <= .0011 for i,t in enumerate(video_times)), 'decoded video clock gaps')
    require(len(audio_times)>1 and all(b>a for a,b in zip(audio_times,audio_times[1:])), 'ordered decoded audio required')
    require(all(peaks>0) and abs(samples/48000-seconds) < .1, 'nonzero stereo and complete audio duration required')
    require(abs(audio_times[0]-video_times[0]) < .1 and abs(audio_times[-1]-video_times[-1]) < .1, 'decoded AV clocks diverged')
    return dict(video_frames=len(video_times), distinct_decoded_frames=len(hashes),
                audio_samples=samples, stereo_peaks=peaks.tolist())


def run(output, seconds, native_args):
    require(output.is_absolute() and output.is_dir() and not output.is_symlink(), 'new owned job output directory required')
    require('CREDENTIALS_DIRECTORY' not in os.environ, 'offline smoke must not receive credentials')
    require(4 <= seconds <= 60, 'existing4–60second offline test range required')
    forbidden = {'--test-output','--test-seconds','--mqtt-config','--unpaced','--assets'}
    require(not any(arg.split('=')[0] in forbidden for arg in native_args), 'native offline args only; output/clock owned by smoke')
    require('--room-config' in native_args and '--native-executable' in native_args
            and '--everyday-playlist' in native_args and '--christmas-playlist' in native_args,
            'actual native renderer and prepared audio/player playlists required')
    sys.path.insert(0,str(GUEST))
    spec = importlib.util.spec_from_file_location('offline_smoke_writer',GUEST/'stream-twin.py')
    writer = importlib.util.module_from_spec(spec);spec.loader.exec_module(writer)
    import room_native_config
    original_loader = room_native_config.load_offline_runtime
    def player_runtime(*args, **kwargs):
        runtime,initial = original_loader(*args, **kwargs)
        if not getattr(runtime,'has_prepared_player',getattr(runtime,'player',None) is not None):
            runtime.close()
            raise ValueError('smoke must exercise the actual prepared player')
        return runtime,initial
    original = writer.encode_twin
    frames = []
    def traced(*args, **kwargs):
        provider = kwargs['frame_source']
        require(kwargs.get('audio_source') is not None, 'actual PCM/player audio clock required')
        class Frames:
            def frame(self, elapsed):
                image,state = provider.frame(elapsed)
                index = round(elapsed*20)
                playback = kwargs['audio_source'].playback(index*2400)
                require(playback['samplePosition'] == index*2400, 'actual produced PCM clock required')
                frames.append(dict(index=index,state=state,sample_position=playback['samplePosition'],
                                   artwork_second=int(playback['elapsedSeconds']),track=playback['index']))
                return image,state
        kwargs['frame_source'] = Frames()
        return original(*args, **kwargs)
    writer.encode_twin = traced
    media = output/'smoke.flv'
    before = sys.argv
    previous_module = sys.modules.get(spec.name)
    sys.modules[spec.name] = writer
    room_native_config.load_offline_runtime = player_runtime
    sys.argv = ['stream-twin.py',*native_args,'--test-output',str(media),'--test-seconds',str(seconds)]
    started = time.monotonic()
    try:
        writer.main()
    finally:
        sys.argv = before
        room_native_config.load_offline_runtime = original_loader
        if previous_module is None:
            sys.modules.pop(spec.name,None)
        else:
            sys.modules[spec.name] = previous_module
    require([row['index'] for row in frames] == list(range(seconds*20)), 'every writer frame must be observed in order')
    require(all(row['state'] in ('room','room-updating') for row in frames), 'holding/unavailable/context gap in smoke')
    require(len({row['artwork_second'] for row in frames}) > 1, 'moving actual player timer required')
    decoded = decode(media,seconds)
    receipt = dict(complete=True,kind='offline-integration-smoke',final_acceptance=False,
                   decoded=decoded,frames=frames,seconds=seconds,elapsed_seconds=time.monotonic()-started,
                   media_sha256=hashlib.sha256(media.read_bytes()).hexdigest())
    with (output/'smoke.json').open('x') as stream:
        json.dump(receipt,stream,indent=2)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seconds',type=int,default=12)
    parser.add_argument('native_args',nargs=argparse.REMAINDER)
    args = parser.parse_args()
    run(args.output,args.seconds,args.native_args[1:] if args.native_args[:1] == ['--'] else args.native_args)
