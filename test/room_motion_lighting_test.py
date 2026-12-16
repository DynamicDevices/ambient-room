# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import hashlib
import json
from pathlib import Path
import sys
import threading
import unittest
from dataclasses import replace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from room_compositor import display_rgb
from room_light_response import response_weights
from room_lz4 import compress_block
from room_motion_lighting import MotionLightResponse
from room_prepare import LatestLightingPreparer
import room_light_incremental_test as fixtures


class MotionLightingTest(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.IncrementalTest(methodName='runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.reference = self.fixture.load()
        self.root = self.fixture.root
        self.changes = np.zeros_like(self.fixture.coefficients, dtype='<f8')
        self.changes[0, 1, 2, :] = -.1
        self.changes[1, 2, 4, :] = .05
        self.changes[23, 3, 5, :] = .1
        self.phase = dict(schema=1, kind='ambient-room-motion-light-phase', index=26, seconds=1.3,
            source_capture_sha256='e'*64, payload_file='phase-26.lz4', payload_bytes=0, blocks=[])
        encoded = bytearray()
        for plane in (0, 1, 23):
            ys, xs = np.nonzero(np.any(self.changes[plane] != 0, axis=2))
            y, x = int(ys[0]), int(xs[0])
            raw = self.changes[plane, y:y+1, x:x+1].tobytes()
            data = compress_block(raw)
            self.phase['blocks'].append(dict(plane=plane, band=0, x=x, y=y, width=1, height=1,
                offset=len(encoded), raw_bytes=len(raw), compressed_bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
            encoded.extend(data)
        self.phase['payload_bytes'] = len(encoded)
        self.encoded = bytes(encoded)
        (self.root/'phase-26.lz4').write_bytes(self.encoded)
        self.manifest = dict(schema=6, kind='ambient-room-motion-light-response', synthetic_fixture=True,
            complete_cycle=False, scene_sha256='b'*64, geometry_sha256='a'*64,
            reference_response_sha256=self.reference.manifest_sha256, reference_seconds=1.25,
            width=8, height=4, fps=20, period=16, phases=[])

    def load(self, **overrides):
        payload = json.dumps(self.phase).encode()
        (self.root/'phase-26.json').write_bytes(payload)
        self.manifest['phases'] = [dict(index=26, seconds=1.3, file='phase-26.json', bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())]
        payload = json.dumps(self.manifest).encode()
        (self.root/'motion.json').write_bytes(payload)
        options = dict(expected_manifest_sha256=hashlib.sha256(payload).hexdigest(), expected_scene='b'*64,
            expected_geometry='a'*64, expected_size=(8, 4), max_asset_bytes=1024*1024, allow_fixture=True,
            backend='python')
        options.update(overrides)
        return MotionLightResponse(self.root/'motion.json', self.root/'response.json', **options)

    def expected(self, mask, color):
        coefficients = self.fixture.coefficients.astype(np.float64)+self.changes
        linear = np.einsum('t,thwc->hwc', response_weights(mask, color).astype(np.float64), coefficients, optimize=False)
        return display_rgb(linear.astype(np.float32), 1.05)

    def test_rgb_patch_matches_separate_copy_and_never_enters_clean_cache(self):
        response = self.load()
        before = response.render(15, '#abcdef', 26)
        original = before.copy()
        patch = np.full((2, 2, 3), 123, np.uint8)
        expected = before.copy(); expected[1:3, 2:4] = patch
        output = response.render(15, '#abcdef', 26, rgb_patch=(2, 1, patch))
        np.testing.assert_array_equal(output, expected)
        np.testing.assert_array_equal(before, original)
        with self.assertRaises(ValueError): output.setflags(write=True)
        patch[:] = 0
        np.testing.assert_array_equal(output, expected)
        np.testing.assert_array_equal(response.render(15, '#abcdef', 26), original)
        for invalid in ((True, 1, patch), (-1, 0, patch), (0, 0, patch.astype(float)),
                        (response.width, 0, patch), (0, response.height, patch)):
            with self.assertRaises(ValueError):
                response.render(15, '#abcdef', 26, rgb_patch=invalid)

    def test_motion_and_lamp_color_changes_match_independent_reference_without_drift(self):
        response = self.load()
        response.render(0, '#83c5ff', 26)
        self.assertEqual(response.stats['pixels_mapped'], 1)
        self.assertEqual(response.stats['pixels_accumulated'], 1)
        for _ in range(30):
            for mask, color in ((0, '#83c5ff'), (1, '#ffffff'), (15, 'unknown'), (3, '#000000')):
                output = response.render(mask, color, 26)
                np.testing.assert_array_equal(output, self.expected(mask, color))
        with self.assertRaises(ValueError):
            output.setflags(write=True)
        self.assertIs(response.render(3, '#000000', 26), output)
        with self.assertRaises(ValueError):
            response.render(3, '#000000', True)
        with self.assertRaises(ValueError):
            response.render(3, '#000000', 25)

    def test_retained_display_owns_readonly_storage_across_updates_and_failure(self):
        response = self.load()
        first = response.render(0, '#83c5ff', 26)
        original = first.tobytes()
        with self.assertRaises(ValueError):
            first.setflags(write=True)
        with self.assertRaises(ValueError):
            first[0, 0, 0] = 0
        for mask, color in ((1, '#ffffff'), (15, 'unknown'), (0, '#83c5ff')):
            later = response.render(mask, color, 26)
            self.assertFalse(np.shares_memory(first, later))
            self.assertEqual(first.tobytes(), original)
        (self.root/'phase-26.lz4').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            response.render(1, '#ffffff', 26)
        self.assertEqual(first.tobytes(), original)

    def test_default_fixture_partial_cycle_wrong_source_reference_and_budget_refused(self):
        for options in (dict(allow_fixture=False), dict(expected_manifest_sha256='f'*64),
                        dict(expected_scene='f'*64), dict(expected_geometry='f'*64), dict(max_asset_bytes=1024),
                        dict(expected_size=(8., 4.))):
            with self.assertRaises(ValueError):
                self.load(**options)
        self.manifest['reference_response_sha256'] = 'f'*64
        with self.assertRaises(ValueError):
            self.load()
        self.manifest['reference_response_sha256'] = self.reference.manifest_sha256
        self.manifest['complete_cycle'] = True
        with self.assertRaises(ValueError):
            self.load()
        self.manifest['complete_cycle'], self.manifest['synthetic_fixture'] = False, False
        with self.assertRaises(ValueError):
            self.load()

    def test_corrupt_late_block_cannot_replace_previous_immutable_output(self):
        response = self.load()
        first = response.render(0, '#ffffff', 26)
        payload = self.root/'phase-26.lz4'
        damaged = bytearray(self.encoded)
        damaged[self.phase['blocks'][1]['offset']] ^= 1
        payload.write_bytes(damaged)
        with self.assertRaises(ValueError):
            response.render(1, '#ffffff', 26)
        self.assertIs(response._output, first)
        np.testing.assert_array_equal(first, self.expected(0, '#ffffff'))
        payload.write_bytes(self.encoded)
        np.testing.assert_array_equal(response.render(1, '#ffffff', 26), self.expected(1, '#ffffff'))

    def test_malformed_block_overlap_bounds_and_offsets_refused(self):
        for field, value in (('offset', 1), ('plane', True), ('plane', 28), ('band', 1),
                             ('x', -1), ('y', 4), ('height', 5), ('raw_bytes', 25), ('compressed_bytes', 1000)):
            original = self.phase['blocks'][0][field]
            self.phase['blocks'][0][field] = value
            with self.assertRaises(ValueError):
                self.load().render(0, '#ffffff', 26)
            self.phase['blocks'][0][field] = original
        self.phase['blocks'].append(self.phase['blocks'][0].copy())
        with self.assertRaises(ValueError):
            self.load().render(0, '#ffffff', 26)

    def test_trailing_symlink_nonfinite_and_negative_payload_refused(self):
        payload = self.root/'phase-26.lz4'
        payload.write_bytes(self.encoded+b'x')
        with self.assertRaises(ValueError):
            self.load().render(0, '#ffffff', 26)
        payload.unlink()
        target = self.root/'real.lz4'
        target.write_bytes(self.encoded)
        payload.symlink_to(target)
        with self.assertRaises(ValueError):
            self.load().render(0, '#ffffff', 26)
        payload.unlink()
        for value in (np.nan, -10):
            raw = np.full((1, 1, 3), value, dtype='<f8').tobytes()
            data = compress_block(raw)
            payload.write_bytes(data)
            block = self.phase['blocks'][0].copy()
            block.update(offset=0, raw_bytes=len(raw), compressed_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            self.phase['blocks'] = [block]
            self.phase['payload_bytes'] = len(data)
            with self.assertRaises(ValueError):
                self.load().render(0, '#ffffff', 26)

    def test_committed_snapshot_survives_future_reference_changes_and_refuses_writes(self):
        reference = self.reference
        reference.render(0, '#ffffff')
        snapshot = reference.snapshot()
        original = snapshot.linear.copy()
        with self.assertRaises(ValueError):
            snapshot.linear.setflags(write=True)
        for mask in (1, 15, 0):
            reference.render(mask, 'unknown')
            np.testing.assert_array_equal(snapshot.linear, original)

    def test_detach_requires_allowance_for_a_retained_writer_generation(self):
        probe = self.load()
        allowance = probe.payload_peak_bytes+probe.width*probe.height*3*8-1
        limited = self.load(max_asset_bytes=allowance)
        with self.assertRaises(ValueError):
            limited.detach_lighting_preparation()
        np.testing.assert_array_equal(limited.render(0, '#ffffff', 26), self.expected(0, '#ffffff'))

    def test_motion_uses_published_snapshot_while_worker_has_committed_another(self):
        response = self.load()
        reference = response.detach_lighting_preparation()
        committed, release = threading.Event(), threading.Event()
        class Gate:
            width, height = reference.width, reference.height
            calls = 0
            def render(self, mask, color):
                image = reference.render(mask, color)
                self.calls += 1
                if self.calls == 2:
                    committed.set()
                    if not release.wait(2):
                        raise RuntimeError('test gate expired')
                return image
            def snapshot(self):
                return reference.snapshot()
        now = [0.]
        worker = LatestLightingPreparer(Gate(), clock=lambda: now[0])
        self.addCleanup(worker.close, 2)
        self.addCleanup(release.set)
        worker.start()
        worker.request(0, '#ffffff', valid_until=10)
        first = worker.wait_current(1)
        self.assertTrue(first.current)
        worker.request(1, '#ffffff', valid_until=10)
        self.assertTrue(committed.wait(1))
        pending = worker.selection()
        self.assertFalse(pending.current)
        for _ in range(10):
            np.testing.assert_array_equal(response.render_selection(pending, 26, clock=lambda: 0), self.expected(0, '#ffffff'))
        with self.assertRaises(ValueError):
            response.render_selection(pending, 26, clock=lambda: 10)
        ticks = iter([0., 10.])
        with self.assertRaises(ValueError):
            response.render_selection(pending, 26, clock=lambda: next(ticks))
        with self.assertRaises(ValueError):
            response.render(1, '#ffffff', 26)
        with self.assertRaises(RuntimeError):
            response.detach_lighting_preparation()
        release.set()
        latest = worker.wait_current(1)
        self.assertTrue(latest.current)
        np.testing.assert_array_equal(response.render_selection(latest, 26, clock=lambda: 0), self.expected(1, '#ffffff'))
        worker.request(1, '#ffffff', valid_until=20)
        self.assertIs(worker.selection().frame.reference, latest.frame.reference)
        with self.assertRaises(ValueError):
            response.render_selection(replace(latest, current=False), 26, clock=lambda: 0)
        bad = replace(latest.frame.reference, scene_sha256='f'*64)
        with self.assertRaises(ValueError):
            response.render(1, '#ffffff', 26, prepared=bad)
        with self.assertRaises(ValueError):
            response.render(0, '#ffffff', 26, prepared=latest.frame.reference)
