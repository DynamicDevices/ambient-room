# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import copy
import datetime
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import wave

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/guest'))
from room_playlist_audio import PlaylistAudioSource
from room_seasonal_audio import SeasonalAudioSource


class PlaylistTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'playlist.wav'
        self.pcm = (np.arange(96001, dtype=np.int64) % 10000 - 5000).astype('<i2')
        with wave.open(str(self.path), 'wb') as output:
            output.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
            output.writeframes(self.pcm.tobytes())
        self.manifest = {'schema': 1, 'sampleRate': 48000, 'channels': 1,
            'frames': len(self.pcm), 'wavSha256': hashlib.sha256(self.path.read_bytes()).hexdigest(),
            'tracks': [{'id': 'a', 'title': 'First', 'startFrame': 0, 'frames': 48000},
                       {'id': 'b', 'title': 'Second', 'startFrame': 48000, 'frames': 48001}]}

    def tearDown(self):
        self.temp.cleanup()

    def seasonal(self, source):
        self.mode = 'off'
        self.now = 1796958000000
        self.observed = self.now
        def snapshot():
            return {'schema': 1, 'records': [{'schema': 1, 'channel': 'christmas.mode',
                'source': 'manual-helper', 'value': self.mode,
                'observed_at': datetime.datetime.fromtimestamp(self.observed / 1000,
                    datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                'expires_at': self.observed + 90000}]}
        return SeasonalAudioSource(np.full(48000, 1000, dtype=np.int16), source,
                                   snapshot, now=lambda: self.now)

    def test_seasonal_playlist_matches_exact_crossfade_and_keeps_both_clocks(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        try:
            seasonal = self.seasonal(source)
            start_weight, target, transition = 0., 0., 0
            previous = 'off'
            for block in range(300):
                self.mode = 'on' if block < 110 or 160 <= block < 180 else 'off'
                position = block * 1024
                if self.mode != previous:
                    start_weight += (target - start_weight) * min(1., (position - transition) / 48000)
                    target, transition = float(self.mode == 'on'), position
                    previous = self.mode
                indices = position + np.arange(1024, dtype=np.int64)
                weight = start_weight + (target - start_weight) * np.clip((indices - transition) / 48000, 0, 1)
                expected = np.rint(1000 * (1 - weight) + self.pcm[indices % len(self.pcm)] * weight).astype(np.int16)
                np.testing.assert_array_equal(seasonal.render()[0], expected)
                self.assertEqual(source.position, seasonal.position)
                self.assertEqual(seasonal.position, position + 1024)
                self.assertEqual(source.playback(position)['playlistFrame'], position % len(self.pcm))
        finally:
            source.close()

    def test_stale_playlist_selection_falls_back_without_resetting_or_renewing_state(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        try:
            seasonal = self.seasonal(source)
            self.mode = 'on'
            for _ in range(50):
                seasonal.render()
            self.now = self.observed + 90000
            for _ in range(50):
                result = seasonal.render()
            self.assertTrue(np.all(result == 1000))
            self.assertEqual(seasonal.selection, 'everyday')
            self.assertEqual(source.position, 100 * 1024)
            self.assertEqual(self.now - self.observed, 90000)
        finally:
            source.close()

    def test_playlist_reuse_close_and_clock_divergence_fail_instead_of_reset(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        try:
            self.assertFalse(source.closed)
            with self.assertRaises(ValueError):
                SeasonalAudioSource(source, source, lambda: {})
            seasonal = self.seasonal(source)
            source.render()
            with self.assertRaises(ValueError):
                seasonal.render()
            with self.assertRaises(ValueError):
                self.seasonal(source)
        finally:
            source.close()
        self.assertTrue(source.closed)
        with self.assertRaises(ValueError):
            self.seasonal(source)

    def test_player_snapshot_uses_rendered_sample_track_boundaries_and_real_fade(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        try:
            seasonal = self.seasonal(source)
            with self.assertRaises(ValueError):
                seasonal.playback(0)
            self.mode = 'on'
            for block in range(150):
                position = seasonal.position
                seasonal.render()
                for sample in {position, position + 1023, 48000, 96001}:
                    if not position <= sample < position + 1024:
                        continue
                    value = seasonal.playback(sample)
                    weight = min(sample / 48000, 1)
                    self.assertEqual(value['samplePosition'], sample)
                    self.assertEqual(value['mix'][1]['gain'], weight)
                    self.assertEqual(value['mix'][0]['gain'], 1 - weight)
                    self.assertEqual(value['levels'], None)
                    winter = value['mix'][1]
                    reference = source.playback(sample)
                    self.assertEqual(winter['index'], reference['index'])
                    self.assertEqual(winter['elapsedSeconds'], reference['trackFrame'] / 48000)
                    if 0 < weight < 1:
                        self.assertIsNotNone(value['transitionTitle'])
                    else:
                        self.assertIsNone(value['transitionTitle'])
                    # The dominant score changes at the actual gain midpoint,
                    # not immediately when the helper changes.
                    self.assertEqual(value['tracks'][value['index']]['id'],
                                     reference['id'] if weight >= .5 else 'everyday')
                for sample in (position - 1, position + 1024, True, 0.5):
                    with self.assertRaises(ValueError):
                        seasonal.playback(sample)
            source.close()
            with self.assertRaises(ValueError):
                seasonal.playback(seasonal.position - 1)
        finally:
            source.close()

    def test_continuous_blocks_preserve_exact_samples_across_multiple_wraps(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        try:
            for _ in range(300):
                position = source.position
                block = source.render()
                self.assertEqual(block.shape, (1, 1024))
                self.assertFalse(block.flags.writeable)
                np.testing.assert_array_equal(block[0], self.pcm[(position + np.arange(1024)) % len(self.pcm)])
                self.assertEqual(source.position, position + 1024)
        finally:
            source.close()

    def test_stereo_keeps_distinct_channels_through_wrap_and_mono_crossfade(self):
        stereo = np.column_stack((self.pcm, -self.pcm)).astype('<i2')
        with wave.open(str(self.path), 'wb') as output:
            output.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
            output.writeframes(stereo.tobytes())
        manifest = copy.deepcopy(self.manifest)
        manifest.update(channels=2, wavSha256=hashlib.sha256(self.path.read_bytes()).hexdigest())
        with self.assertRaises(ValueError):
            PlaylistAudioSource(self.path, {**manifest, 'channels': 1})
        source = PlaylistAudioSource(self.path, manifest)
        try:
            for block in range(200):
                result = source.render()
                expected = stereo[(block * 1024 + np.arange(1024)) % len(stereo)]
                self.assertEqual(result.shape, (1, 2048))
                np.testing.assert_array_equal(result.reshape(1024, 2), expected)
                self.assertEqual(source.position, (block + 1) * 1024)
        finally:
            source.close()
        source = PlaylistAudioSource(self.path, manifest)
        try:
            seasonal = self.seasonal(source)
            self.mode = 'on'
            for block in range(200):
                indices = block * 1024 + np.arange(1024)
                weight = np.clip(indices / 48000, 0, 1)[:, None]
                expected = np.rint(1000 * (1 - weight) + stereo[indices % len(stereo)] * weight).astype(np.int16)
                np.testing.assert_array_equal(seasonal.render().reshape(1024, 2), expected)
                self.assertEqual(seasonal.channels, 2)
                self.assertEqual(source.position, seasonal.position)
                self.assertEqual(seasonal.playback(block * 1024)['samplePosition'], block * 1024)
        finally:
            source.close()

    def test_metadata_uses_exact_encoded_position_and_wrap(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        try:
            for position, index, frame in [(47999, 0, 47999), (48000, 1, 0), (96001, 0, 0)]:
                result = source.playback(position)
                self.assertEqual((result['index'], result['trackFrame']), (index, frame))
            for invalid in [True, -1, 1.5]:
                with self.assertRaises(ValueError):
                    source.playback(invalid)
        finally:
            source.close()

    def test_manifest_corruption_symlink_and_existing_track_bound_are_rejected(self):
        for mutate in [lambda m: m.update(frames=1), lambda m: m.update(wavSha256='0'*64),
                       lambda m: m.update(schema=True), lambda m: m.update(channels=True),
                       lambda m: m.update(channels=0), lambda m: m.update(channels=3),
                       lambda m: m['tracks'][1].update(startFrame=1),
                       lambda m: m['tracks'][0].update(frames=120*48000+1)]:
            manifest = copy.deepcopy(self.manifest)
            mutate(manifest)
            with self.assertRaises(ValueError):
                PlaylistAudioSource(self.path, manifest)
        link = self.path.with_name('link.wav')
        link.symlink_to(self.path)
        with self.assertRaises(OSError):
            PlaylistAudioSource(link, self.manifest)

    def test_close_is_idempotent_and_refuses_further_frames(self):
        source = PlaylistAudioSource(self.path, self.manifest)
        source.close()
        source.close()
        with self.assertRaises(RuntimeError):
            source.render()


if __name__ == '__main__':
    unittest.main()
