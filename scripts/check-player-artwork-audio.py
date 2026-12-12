#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Finite real accepted-PCM clock -> prepared artwork probe, no codec/network.

Everyday PCM is explicitly a one-second silent diagnostic fixture matching the
prepared input, not the production soundtrack. Does not qualify a room frame.
"""
import datetime
import json
import os
from pathlib import Path
import stat
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).parent / 'guest'))
from room_playlist_audio import PlaylistAudioSource
from room_seasonal_audio import SeasonalAudioSource, RATE
from room_audio_clock_frames import AudioClockFrameSource
from room_player_artwork import PreparedPlayerArtwork, player_artwork_key


def manifest(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'r') as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError('regular prepared manifest required')
        return json.load(handle)


def check(art_root, pcm_root, seconds):
    if type(seconds) is not int or seconds < 1:
        raise ValueError('positive finite probe duration required')
    prepared = manifest(art_root / 'artwork.json')
    score = manifest(pcm_root / 'playlist.json')
    audio = PlaylistAudioSource(pcm_root / 'playlist.wav', score)
    artwork = None
    keys, identities, fades, frames = set(), set(), 0, seconds * 20
    base = int(datetime.datetime(2026, 12, 11, 3, tzinfo=datetime.timezone.utc).timestamp() * 1000)
    clock = [base]
    seasonal = None
    try:
        artwork = PreparedPlayerArtwork(art_root, prepared,
            player_source_sha256=prepared['player_source_sha256'], allow_fixture=True)
        def snapshot():
            # Middle quarter has genuinely stale synthetic metadata, not off.
            stale = base + seconds * 500 <= clock[0] < base + seconds * 750
            observed = base - 90000 if stale else clock[0]
            return {'schema': 1, 'records': [{'schema': 1, 'channel': 'christmas.mode', 'value': 'on',
                'source': 'manual-helper', 'observed_at': datetime.datetime.fromtimestamp(observed / 1000,
                    datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                'expires_at': observed + 90000}]}
        seasonal = SeasonalAudioSource(np.zeros(RATE, np.int16), audio, snapshot, now=lambda: clock[0])
        class Probe:
            def frame_with_playback(self, phase, playback):
                nonlocal fades
                image = artwork.texture(playback)
                if image is None:
                    raise ValueError('actual produced PCM has no matching prepared artwork')
                keys.add(player_artwork_key(playback))
                identities.add(playback['tracks'][playback['index']]['id'])
                fades += playback['transitionTitle'] is not None
                if image.shape != (360, 640, 3) or image.flags.writeable:
                    raise ValueError('owned original texture required')
                return image, 'diagnostic-artwork'
        provider = AudioClockFrameSource(Probe(), seasonal)
        for index in range(frames):
            sample = index * 2400
            while seasonal.position <= sample:
                # The wire timestamp has millisecond precision. Expiry must be
                # exactly that timestamp +90000, not a fractional PCM clock.
                clock[0] = base + seasonal.position * 1000 // RATE
                seasonal.render()
            before = seasonal.position
            _, state = provider.frame(index / 20)
            if seasonal.position != before or state != 'diagnostic-artwork':
                raise ValueError('probe advanced clock or manufactured a room output')
        if not {row['id'] for row in audio.tracks}.issubset(identities) or 'everyday' not in identities or not fades:
            raise ValueError('probe did not cover every accepted track and seasonal transition')
        return {'complete': True, 'video_clock_frames': frames, 'pcm_samples_produced': seasonal.position,
            'distinct_artwork_images': len(keys), 'track_ids': sorted(identities), 'crossfade_frames': fades,
            'christmas_playlist_frames': audio.frames, 'playlist_wraps': seasonal.position // audio.frames,
            'everyday_source': 'one-second silent diagnostic fixture', 'room_frame_qualified': False,
            'encoder_started': False, 'live_acceptance': False}
    finally:
        if artwork is not None:
            artwork.close()
        audio.close()


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise ValueError('Provide private prepared-artwork root, accepted PCM root and finite seconds')
    print(json.dumps(check(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])), sort_keys=True))
