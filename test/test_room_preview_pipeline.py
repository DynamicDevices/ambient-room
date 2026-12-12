# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
from pathlib import Path
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).parents[1]/'scripts/guest'))
from room_preview_pipeline import PreviewFramePipeline


class PreviewPipelineTests(unittest.TestCase):
    def setUp(self):
        self.clock = 0
        self.snapshot = {'records': [{'expires_at': 1000}]}
        self.calls = []

        class Render:
            presentation_state = 'room'
            def __call__(renderer, snapshot, now, elapsed):
                self.calls.append((snapshot, now, elapsed))
                return round(elapsed*20)
        self.render = Render()

    def pipeline(self, **kw):
        return PreviewFramePipeline(self.render, lambda: self.snapshot, self.snapshot, 0,
                                    synthetic_preview=True, now=lambda: self.clock, **kw)

    def test_requires_explicit_synthetic_opt_in(self):
        with self.assertRaises(ValueError):
            PreviewFramePipeline(self.render, lambda: self.snapshot, self.snapshot, 0)

    def test_exact_order_one_ahead_and_owned_inputs(self):
        with self.pipeline() as pipe:
            self.assertEqual(pipe(self.snapshot, 0, 0), 0)
            with pipe._condition:
                self.assertTrue(pipe._condition.wait_for(lambda: pipe._ready is not None, 1))
            self.assertEqual(len(self.calls), 1)
            self.assertIsNot(self.calls[0][0], self.snapshot)
            self.assertEqual(pipe(self.snapshot, 0, .05), 1)
            self.assertEqual(pipe(self.snapshot, 0, .1), 2)
            self.assertEqual(pipe.presentation_state, 'room')
        self.assertFalse(pipe._thread.is_alive())

    def test_refuses_skip_duplicate_and_expired_seed(self):
        with self.pipeline() as pipe:
            with self.assertRaises(ValueError):
                pipe(self.snapshot, 0, .05)
            self.clock = 1001
            with self.assertRaises(ValueError):
                pipe(self.snapshot, 1001, 0)

    def test_expiry_during_preparation_fails_closed(self):
        entered, release = threading.Event(), threading.Event()
        original = self.render
        class Blocked:
            presentation_state = 'room'
            def __call__(renderer, snapshot, now, elapsed):
                entered.set()
                release.wait(1)
                return original(snapshot, now, elapsed)
        self.render = Blocked()
        try:
            with self.pipeline() as pipe:
                pipe(self.snapshot, 0, 0)
                self.assertTrue(entered.wait(1))
                self.clock = 1001
                release.set()
                with self.assertRaises(RuntimeError):
                    pipe(self.snapshot, 1001, .05)
        finally:
            release.set()

    def test_worker_failure_is_not_retried_and_closed_pipeline_refuses(self):
        class Broken:
            presentation_state = 'room'
            def __call__(renderer, *args):
                raise ValueError('private detail must not escape')
        self.render = Broken()
        with self.pipeline() as pipe:
            pipe(self.snapshot, 0, 0)
            with self.assertRaisesRegex(RuntimeError, '^preview preparation failed'):
                pipe(self.snapshot, 0, .05)
        with self.assertRaises(ValueError):
            pipe(self.snapshot, 0, .05)
