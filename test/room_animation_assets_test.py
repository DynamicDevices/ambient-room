# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import weakref
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/guest'))
from room_animation_assets import AnimationAssets


class AnimationAssetsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.background = np.ones((70, 130, 3), dtype='<f4')
        buffer = io.BytesIO()
        np.save(buffer, self.background, allow_pickle=False)
        background = self.save('background.npy', buffer.getvalue())
        background['context_sha256'] = hashlib.sha256(self.background.tobytes()).hexdigest()
        self.frames = []
        for index in range(2):
            raw = np.full((1, 64, 64, 3), -.125*(index+1), dtype='<f4').tobytes()
            payload = {**self.save(f'frame-{index}.zlib', zlib.compress(raw)), 'raw_bytes': len(raw)}
            self.frames.append({'schema': 1, 'index': index, 'tiles': [[64, 0, 64, 64]], 'payload': payload})
        self.manifest = {'schema': 3, 'kind': 'ambient-room-compressed-animation', 'synthetic_fixture': True,
                         'state_sha256': 'a'*64, 'scene_sha256': 'b'*64, 'width': 130, 'height': 70,
                         'exposure': 1.05, 'fps': 20, 'frames': 2, 'background': background, 'frame_records': []}

    def save(self, name, data):
        (self.root/name).write_bytes(data)
        return {'file': name, 'sha256': hashlib.sha256(data).hexdigest()}

    def publish(self):
        self.manifest['frame_records'] = [self.save(f'frame-{i}.json', json.dumps(frame).encode()) for i, frame in enumerate(self.frames)]
        (self.root/'atlas.json').write_text(json.dumps(self.manifest))

    def load(self, **overrides):
        self.publish()
        options = dict(expected_state='a'*64, expected_scene='b'*64, max_asset_bytes=1024*1024,
                       expected_size=(130, 70), allow_fixture=True)
        options.update(overrides)
        return AnimationAssets(self.root/'atlas.json', **options)

    def replace_payload(self, data, index=0):
        self.frames[index]['payload'].update(self.save(f'frame-{index}.zlib', data))

    def test_exact_reconstruction_immutable_single_frame_cache_and_wrap(self):
        assets = self.load()
        first = assets.frame(0)
        self.assertIs(first, assets.frame(0))
        for value in (assets.background, first[0].frames):
            with self.assertRaises(ValueError):
                value.setflags(write=True)
        del value
        compositor = assets.compositor(backend='python')
        compositor.render(first, 0)
        self.assertEqual(compositor.working[0, 64, 0], .875)
        old = weakref.ref(first[0].frames)
        del first
        second = assets.frame(1)
        self.assertIsNone(old())
        compositor.render(second, .05)
        self.assertEqual(compositor.working[0, 64, 0], .75)
        self.assertEqual(compositor.working[65, 64, 0], 1)
        self.assertIs(assets.at(.05), second)
        self.assertIs(assets.at(.15), second)
        self.assertIs(assets.at(.2), assets.frame(0))

    def test_default_refuses_fixture_wrong_context_dimensions_and_budget(self):
        for options in ({'allow_fixture': False}, {'expected_state': 'c'*64}, {'expected_scene': 'c'*64},
                        {'expected_size': (1920, 1080)}, {'max_asset_bytes': 100}, {'max_asset_bytes': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.load(**options)

    def test_bad_geometry_and_extra_fields(self):
        original = copy.deepcopy(self.frames)
        for tiles in ([[0, 0, 64, 64], [0, 0, 64, 64]], [[1, 0, 64, 64]], [[128, 64, 3, 6]], [[True, 0, 64, 64]], [[0, 70, 64, 0]]):
            self.frames = copy.deepcopy(original)
            self.frames[0]['tiles'] = tiles
            with self.subTest(tiles=tiles), self.assertRaises(ValueError):
                self.load()
        self.frames = original
        self.frames[0]['unexpected'] = True
        with self.assertRaises(ValueError):
            self.load()

    def test_bounded_decoder_rejects_bomb_trailing_concatenated_and_truncated_streams(self):
        original = (self.root/'frame-0.zlib').read_bytes()
        for payload in (zlib.compress(b'\0'*(64*64*12+100000)), original+b'x', original+zlib.compress(b''), original[:-1], b'bad'):
            self.replace_payload(payload)
            assets = self.load()
            with self.subTest(size=len(payload)), self.assertRaises(ValueError):
                assets.frame(0)

    def test_nonfinite_signed_pixels_fail_but_empty_frame_is_valid(self):
        raw = np.full((64, 64, 3), np.nan, dtype='<f4').tobytes()
        self.replace_payload(zlib.compress(raw))
        assets = self.load()
        with self.assertRaises(ValueError):
            assets.frame(0)
        self.frames[0]['tiles'] = []
        self.frames[0]['payload']['raw_bytes'] = 0
        self.replace_payload(zlib.compress(b''))
        self.assertEqual(self.load().frame(0), ())

    def test_payload_mutation_is_checked_at_decode_and_clears_previous_cache(self):
        assets = self.load()
        old = weakref.ref(assets.frame(0)[0].frames)
        (self.root/'frame-1.zlib').write_bytes(b'bad')
        with self.assertRaises(ValueError):
            assets.frame(1)
        self.assertIsNone(old())
        self.assertIsNone(assets._index)

    def test_paths_and_symlinks_refused(self):
        self.frames[0]['payload']['file'] = '../escape.zlib'
        with self.assertRaises(ValueError):
            self.load()
        self.frames[0]['payload']['file'] = 'frame-0.zlib'
        original = self.root/'frame-0.zlib'
        original.rename(self.root/'real.zlib')
        original.symlink_to('real.zlib')
        with self.assertRaises(ValueError):
            self.load()

    def test_duplicate_json_keys_and_background_trailing_bytes_refused(self):
        self.publish()
        path = self.root/'atlas.json'
        path.write_text(path.read_text().replace('"schema": 3', '"schema": 3, "schema": 3'))
        with self.assertRaises(ValueError):
            AnimationAssets(path, expected_state='a'*64, expected_scene='b'*64, max_asset_bytes=1024*1024,
                            expected_size=(130, 70), allow_fixture=True)
        record = self.manifest['background']
        record.update(self.save('background.npy', (self.root/'background.npy').read_bytes()+b'x'))
        with self.assertRaises(ValueError):
            self.load()

    def test_missing_frame_order_raw_length_and_invalid_times(self):
        self.frames[0]['index'] = 1
        with self.assertRaises(ValueError):
            self.load()
        self.frames[0]['index'] = 0
        self.frames[0]['payload']['raw_bytes'] = 1
        with self.assertRaises(ValueError):
            self.load()
        self.frames[0]['payload']['raw_bytes'] = 64*64*12
        assets = self.load()
        for index in (-1, 2, True, 0.0):
            with self.assertRaises(ValueError):
                assets.frame(index)
        for seconds in (-1, True, float('inf'), float('nan')):
            with self.assertRaises(ValueError):
                assets.at(seconds)


if __name__ == '__main__':
    unittest.main()
