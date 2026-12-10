# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from room_compositor import display_rgb
from room_light_response import FrozenLightResponse, compile_response, evaluate_response, response_key, response_weights
from room_state import source
from room_lz4 import compress_block
import room_light_interactions_test as interaction_fixture


class LightResponseTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.coefficients = np.zeros((28, 4, 8, 3), dtype='<f4')
        self.coefficients[0], self.coefficients[23] = .25, .75
        self.coefficients[1:5], self.coefficients[5:8] = .1, .2
        self.coefficients[8:11], self.coefficients[11:23], self.coefficients[24:28] = .01, .02, .03
        self.manifest = dict(schema=4, kind='ambient-room-frozen-pose-light-response', synthetic_fixture=True,
                             geometry_sha256='a'*64, scene_sha256='b'*64, seconds=1.25,
                             width=8, height=4, exposure=1.05, strips=[])
        self.pack()

    def pack(self):
        self.manifest['strips'] = []
        for index, y in enumerate((0, 2)):
            raw = self.coefficients[:, y:y+2].tobytes()
            data = zlib.compress(raw)
            name = f'strip-{index}.zlib'
            (self.root/name).write_bytes(data)
            self.manifest['strips'].append(dict(file=name, sha256=hashlib.sha256(data).hexdigest(), y=y, height=2,
                                                raw_bytes=len(raw), compressed_bytes=len(data)))

    def load(self, **overrides):
        path = self.root/'response.json'
        path.write_text(json.dumps(self.manifest))
        options = dict(expected_geometry='a'*64, expected_scene='b'*64, expected_seconds=1.25,
                       max_asset_bytes=1024*1024, expected_size=(8, 4), allow_fixture=True)
        options.update(overrides)
        return FrozenLightResponse(path, **options)

    def test_strip_evaluation_cache_and_immutable_prior_outputs(self):
        response = self.load()
        output = response.render(5, '#ffb76b')
        expected = display_rgb(evaluate_response(self.coefficients, response_weights(5, '#ffb76b')), 1.05)
        np.testing.assert_array_equal(output, expected)
        self.assertIs(output, response.render(5, '#FFB76B'))
        with self.assertRaises(ValueError):
            output.setflags(write=True)
        changed = response.render(0, 'unknown')
        self.assertFalse(np.array_equal(output, changed))
        np.testing.assert_array_equal(output, expected)
        self.assertIs(changed, response.render(0, 'unavailable'))

    def test_refuses_fixture_wrong_geometry_pose_scene_and_budget(self):
        for options in ({'allow_fixture': False}, {'expected_geometry': 'c'*64}, {'expected_scene': 'c'*64},
                        {'expected_seconds': 0}, {'max_asset_bytes': 100}, {'max_asset_bytes': True},
                        {'expected_size': (1920, 1080)}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.load(**options)

    def test_fast_os_codec_matches_legacy_response_and_refuses_corruption(self):
        expected = self.load().render(15, '#83c5ff')
        self.manifest['codec'] = 'lz4-block'
        for row in self.manifest['strips']:
            raw = zlib.decompress((self.root/row['file']).read_bytes())
            row['file'] = row['file'].replace('.zlib', '.lz4')
            data = compress_block(raw)
            (self.root/row['file']).write_bytes(data)
            row.update(sha256=hashlib.sha256(data).hexdigest(), compressed_bytes=len(data))
        response = self.load()
        np.testing.assert_array_equal(response.render(15, '#83c5ff'), expected)
        row = self.manifest['strips'][0]
        bad = (self.root/row['file']).read_bytes()+b'trailing'
        (self.root/row['file']).write_bytes(bad)
        row.update(sha256=hashlib.sha256(bad).hexdigest(), compressed_bytes=len(bad))
        with self.assertRaises(ValueError):
            self.load().render(15, '#83c5ff')

    def test_geometry_json_paths_and_coverage(self):
        original = copy.deepcopy(self.manifest)
        for key, value in (('y', 1), ('height', 3), ('file', '../strip.zlib'), ('raw_bytes', 1), ('compressed_bytes', -1)):
            self.manifest = copy.deepcopy(original)
            self.manifest['strips'][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.load()
        self.manifest = original
        self.manifest['extra'] = True
        with self.assertRaises(ValueError):
            self.load()

    def test_corruption_bomb_trailing_and_symlink_are_refused(self):
        original = copy.deepcopy(self.manifest)
        path = self.root/'strip-0.zlib'
        good = path.read_bytes()
        for data in (b'bad', good[:-1], good+b'trailing', good+zlib.compress(b''), zlib.compress(b'\0'*100000)):
            self.manifest = copy.deepcopy(original)
            path.write_bytes(data)
            self.manifest['strips'][0].update(sha256=hashlib.sha256(data).hexdigest(), compressed_bytes=len(data))
            response = self.load()
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                response.render(1, '#ffffff')
        path.unlink()
        path.symlink_to('strip-1.zlib')
        self.manifest = original
        with self.assertRaises(ValueError):
            self.load().render(1, '#ffffff')

    def test_nonfinite_or_negative_response_fails_without_relabelling_cached_state(self):
        response = self.load()
        old = response.render(0, '#000000')
        (self.root/'strip-0.zlib').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            response.render(1, '#ffffff')
        self.assertIs(old, response.render(0, '#000000'))
        for value in (np.nan, -100):
            self.coefficients[1] = value
            self.pack()
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load().render(1, '#000000')

    def test_compiled28_planes_match_independent_polynomial(self):
        fixture = interaction_fixture.LightInteractionsTest()
        fixture.setUp()
        compiled = compile_response(fixture.samples)
        for mask in range(16):
            for color in ('#83c5ff', '#ffb76b', '#00ff80', '#ffffff', '#000000', 'unknown'):
                np.testing.assert_allclose(evaluate_response(compiled, response_weights(mask, color)),
                                           fixture.truth(mask, color), rtol=2e-6, atol=2e-6)
        for mask in (-1, 16, True):
            with self.assertRaises(ValueError):
                response_weights(mask, '#ffffff')
        with self.assertRaises(ValueError):
            response_weights(0, None)

    def test_context_key_ignores_only_lamp_rgb_not_geometry_or_stale_print_progress(self):
        now = 1796896800000
        stamp = datetime.datetime.fromtimestamp(now/1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        def row(channel, value, **extra):
            return dict(schema=1, channel=channel, source=source(channel), value=value,
                        observed_at=stamp, expires_at=now+90000, **extra)
        snapshot = {'schema': 1, 'records': [row('lights.tall', 'on'), row('cheerlights.color', '#00ff80'),
                                           row('printers.a1', 'printing', progress=43), row('outside.weather', 'rain')]}
        first = response_key(snapshot, now, 'closed')
        snapshot['records'][0]['value'] = 'off'
        snapshot['records'][1]['value'] = 'unknown'
        self.assertEqual(first, response_key(snapshot, now, 'closed'))
        snapshot['records'][2]['progress'] = 44
        self.assertNotEqual(first, response_key(snapshot, now, 'closed'))
        self.assertNotEqual(first, response_key(snapshot, now+90001, 'closed'))
        snapshot['records'].append(snapshot['records'][0])
        with self.assertRaises(ValueError):
            response_key(snapshot, now, 'closed')


if __name__ == '__main__':
    unittest.main()
