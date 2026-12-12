# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from room_compositor import display_rgb
from room_light_response import load_light_response, response_weights
from room_lz4 import compress_block


class IncrementalTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.coefficients = np.zeros((28, 4, 8, 3), dtype='<f4')
        self.coefficients[0], self.coefficients[23] = .25, .75
        self.coefficients[1:5], self.coefficients[5:8] = .1, .2
        self.coefficients[8:11], self.coefficients[11:23], self.coefficients[24:28] = .01, .02, .03
        self.manifest = dict(schema=5, kind='ambient-room-frozen-pose-incremental-light-response',
                             synthetic_fixture=True, geometry_sha256='a'*64, scene_sha256='b'*64,
                             seconds=1.25, width=8, height=4, exposure=1.05, codec='lz4-block',
                             parent_response_sha256='c'*64, planes=[])
        self.pack()

    def pack(self):
        self.manifest['planes'] = []
        for index, coefficients in enumerate(self.coefficients):
            raw = coefficients.tobytes()
            data = compress_block(raw)
            name = f'plane-{index}.lz4'
            (self.root/name).write_bytes(data)
            block = dict(offset=0, compressed_bytes=len(data), raw_bytes=len(raw), sha256=hashlib.sha256(data).hexdigest(), y=0, height=4)
            self.manifest['planes'].append(dict(index=index, file=name, bytes=len(data), blocks=[block]))

    def load(self, **overrides):
        path = self.root/'response.json'
        path.write_text(json.dumps(self.manifest))
        options = dict(expected_geometry='a'*64, expected_scene='b'*64, expected_seconds=1.25,
                       max_asset_bytes=1024*1024, expected_size=(8, 4), allow_fixture=True)
        options.update(overrides)
        return load_light_response(path, **options)

    def stateless(self, mask, color):
        weights = response_weights(mask, color).astype(np.float64)
        return np.einsum('t,thwc->hwc', weights, self.coefficients.astype(np.float64), optimize=False)

    def test_selective_lamp_update_skips_unneeded_planes_and_preserves_immutable_frames(self):
        response = self.load()
        first = response.render(0, '#83c5ff')
        before = response.stats['planes_read']
        second = response.render(1, '#83c5ff')
        self.assertEqual(response.stats['planes_read']-before, 4)  # lamp+3RGB cross terms
        np.testing.assert_array_equal(second, display_rgb(self.stateless(1, '#83c5ff').astype(np.float32), 1.05))
        self.assertFalse(np.array_equal(first, second))
        with self.assertRaises(ValueError):
            second.setflags(write=True)
        self.assertIs(response.render(1, '#83C5FF'), second)

    def test_signed_unit_weights_skip_multiply_and_match_ordered_float64_reference(self):
        rng = np.random.default_rng(42)
        self.coefficients[:] = rng.uniform(-1, 1, self.coefficients.shape).astype('<f4')
        self.pack()
        response = self.load()
        weights = np.zeros(28, dtype=np.float64)
        weights[1], weights[2], weights[3] = 1, -1, .75
        initial = rng.uniform(2, 4, self.coefficients.shape[1:]).astype(np.float64)
        expected = initial.copy()
        for index in (1, 2, 3):
            expected += np.multiply(self.coefficients[index], weights[index], dtype=np.float64)
        actual = initial.copy()
        with patch('room_light_incremental.np.multiply', wraps=np.multiply) as multiply:
            response._add(actual, weights)
        self.assertEqual(multiply.call_count, 1, 'only the nonunit weight needs a multiply')
        self.assertEqual(actual.tobytes(), expected.tobytes())
        self.assertEqual(response.stats['blocks_read'], 3)

    def test_reversals_against_stateless_reference_without_accumulating_float32_drift(self):
        response = self.load()
        for index in range(500):
            mask, color = [(15, '#83c5ff'), (0, '#000000'), (3, 'unknown'), (5, '#ffb76b')][index % 4]
            output = response.render(mask, color)
            expected = self.stateless(mask, color)
            np.testing.assert_allclose(response._linear, expected, rtol=0, atol=1e-12)
            np.testing.assert_array_equal(output, display_rgb(expected.astype(np.float32), 1.05))

    def test_unknown_transition_rebuilds_only_five_terms_instead_of_removing_twenty_eight(self):
        response = self.load()
        response.render(15, '#83c5ff')
        before = response.stats['planes_read']
        response.render(15, 'unknown')
        self.assertEqual(response.stats['planes_read']-before, 5)
        self.assertEqual(response.stats['absolute_builds'], 2)

    def test_default_refusal_exact_context_pose_and_payload_budget(self):
        for options in ({'allow_fixture': False}, {'expected_geometry': 'd'*64}, {'expected_scene': 'd'*64},
                        {'expected_seconds': 0}, {'max_asset_bytes': 100}, {'max_asset_bytes': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.load(**options)

    def test_metadata_offsets_geometry_and_unreviewed_paths_refused(self):
        original = copy.deepcopy(self.manifest)
        for key, value in (('offset', 1), ('height', 3), ('y', 1), ('raw_bytes', 1), ('compressed_bytes', -1)):
            self.manifest = copy.deepcopy(original)
            self.manifest['planes'][0]['blocks'][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.load()
        self.manifest = original
        self.manifest['planes'][0]['file'] = '../escape.lz4'
        with self.assertRaises(ValueError):
            self.load()

    def test_failed_update_does_not_poison_cache_or_accumulator(self):
        response = self.load()
        old = response.render(0, '#000000')
        old_linear = response._linear.copy()
        # A later term fails after one earlier term has already changed the
        # candidate. Nothing may leak into committed state.
        (self.root/'plane-13.lz4').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            response.render(1, '#ffffff')
        np.testing.assert_array_equal(response._linear, old_linear)
        self.assertIs(response.render(0, '#000000'), old)

    def test_nonfinite_and_negative_coefficients_and_symlinks_refused_on_use(self):
        for value in (np.nan, -100):
            self.coefficients[1] = value
            self.pack()
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load().render(1, '#000000')
        self.coefficients[1] = .1
        self.pack()
        path = self.root/'plane-0.lz4'
        path.unlink()
        path.symlink_to('plane-1.lz4')
        with self.assertRaises(ValueError):
            self.load().render(0, '#000000')

    def test_trailing_or_bomb_blocks_cannot_exceed_derived_expansion_length(self):
        for data in (compress_block(b'\0'*10000), compress_block(self.coefficients[0].tobytes())+b'trailing'):
            self.pack()
            plane = self.manifest['planes'][0]
            (self.root/plane['file']).write_bytes(data)
            plane['bytes'] = len(data)
            plane['blocks'][0].update(compressed_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            with self.assertRaises(ValueError):
                self.load().render(0, '#000000')


if __name__ == '__main__':
    unittest.main()
