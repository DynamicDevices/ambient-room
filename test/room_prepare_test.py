# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
from pathlib import Path
import sys
import threading
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from room_prepare import LatestLightingPreparer


class ControlledResponse:
    width, height = 2, 1

    def __init__(self):
        self.started, self.release = threading.Event(), threading.Event()
        self.calls = []
        self.fail_masks = set()

    def render(self, mask, color):
        self.calls.append((mask, color))
        if len(self.calls) == 1:
            self.started.set()
            if not self.release.wait(2):
                raise RuntimeError('test gate expired')
        if mask in self.fail_masks:
            raise RuntimeError('private exception detail must not escape')
        return np.frombuffer(bytes([mask])*6, dtype=np.uint8).reshape(1, 2, 3)


class PrepareTest(unittest.TestCase):
    def make(self):
        renderer = ControlledResponse()
        now = [0.]
        worker = LatestLightingPreparer(renderer, clock=lambda: now[0])
        self.addCleanup(worker.close, 2)
        self.addCleanup(renderer.release.set)
        return worker, renderer, now

    def test_one_pending_slot_supersedes_and_never_publishes_old_completion(self):
        worker, renderer, now = self.make()
        worker.start()
        worker.request(0, 'unknown', valid_until=10)
        self.assertTrue(renderer.started.wait(1))
        worker.request(1, '#ffffff', valid_until=10)
        final_version = worker.request(2, '#ffb76b', valid_until=10)
        self.assertIsNone(worker.selection().frame)
        renderer.release.set()
        result = worker.wait_current(1)
        self.assertTrue(result.current)
        self.assertEqual(result.frame.request.version, final_version)
        self.assertEqual(result.frame.request.mask, 2)
        self.assertEqual([row[0] for row in renderer.calls], [0, 2])
        self.assertEqual(worker.counts()['superseded'], 1)

    def test_same_parameter_freshness_update_does_not_cancel_inflight_work(self):
        worker, renderer, now = self.make()
        worker.start()
        first = worker.request(3, '#ABCDEF', valid_until=1)
        self.assertTrue(renderer.started.wait(1))
        now[0] = .5
        self.assertEqual(worker.request(3, '#abcdef', valid_until=10), first)
        renderer.release.set()
        result = worker.wait_current(1)
        self.assertTrue(result.current)
        self.assertEqual(result.frame.request.valid_until, 10)
        self.assertEqual(len(renderer.calls), 1)
        now[0] = 11
        self.assertIsNone(worker.selection().frame)
        renewed = worker.request(3, '#abcdef', valid_until=20)
        self.assertNotEqual(first, renewed)
        self.assertTrue(worker.wait_current(1).current)

    def test_expired_request_skips_work_and_new_fresh_event_recovers(self):
        worker, renderer, now = self.make()
        worker.request(1, 'unknown', valid_until=-1)
        worker.start()
        with worker._condition:
            self.assertTrue(worker._condition.wait_for(lambda: worker._counts['expired'] == 1, 1))
        self.assertEqual(renderer.calls, [])
        self.assertIsNone(worker.selection().frame)
        worker.request(1, 'unknown', valid_until=10)
        self.assertTrue(renderer.started.wait(1))
        now[0] = 11
        renderer.release.set()
        with worker._condition:
            self.assertTrue(worker._condition.wait_for(lambda: worker._counts['expired'] == 2, 1))
        self.assertIsNone(worker.selection().frame)
        worker.request(1, 'unknown', valid_until=20)
        self.assertTrue(worker.wait_current(1).current)

    def test_pending_selection_exposes_prior_frame_as_not_current_and_expiry_removes_it(self):
        worker, renderer, now = self.make()
        renderer.release.set()
        worker.start()
        worker.request(0, 'unknown', valid_until=10)
        first = worker.wait_current(1)
        self.assertTrue(first.current)
        # Hold the condition so the worker cannot complete the new generation
        # before this deterministic observation of the writer-side API.
        with worker._condition:
            worker.request(4, '#ffffff', valid_until=10)
            selected = worker.selection()
            self.assertIs(selected.frame, first.frame)
            self.assertFalse(selected.current)
            self.assertNotEqual(selected.requested.version, selected.frame.request.version)
            now[0] = 11
            self.assertIsNone(worker.selection().frame)

    def test_failure_is_sanitized_and_different_request_can_recover(self):
        worker, renderer, now = self.make()
        renderer.release.set()
        renderer.fail_masks.add(1)
        worker.start()
        worker.request(1, '#ffffff', valid_until=10)
        result = worker.wait_current(1)
        self.assertFalse(result.current)
        self.assertEqual(result.failure, 'render-failed')
        self.assertNotIn('private', repr(result))
        worker.request(2, '#ffffff', valid_until=10)
        self.assertTrue(worker.wait_current(1).current)

    def test_bounded_close_does_not_spawn_replacement_or_allow_more_requests(self):
        worker, renderer, now = self.make()
        worker.start()
        worker.request(1, 'unknown', valid_until=10)
        self.assertTrue(renderer.started.wait(1))
        with self.assertRaises(RuntimeError):
            worker.close(0)
        self.assertIsNone(worker.selection().frame)
        with self.assertRaises(RuntimeError):
            worker.start()
        with self.assertRaises(RuntimeError):
            worker.request(2, 'unknown', valid_until=10)
        renderer.release.set()
        worker.close(1)

    def test_invalid_parameters_and_time_bounds_fail_before_start(self):
        worker, renderer, now = self.make()
        for kwargs in (dict(mask=True, color='unknown', valid_until=1), dict(mask=1, color='red', valid_until=1),
                       dict(mask=1, color='unknown', valid_until=float('inf')),
                       dict(mask=1, color='unknown', valid_until=True)):
            with self.assertRaises(ValueError):
                worker.request(**kwargs)
        for timeout in (-1, float('nan'), True):
            with self.assertRaises(ValueError):
                worker.close(timeout)
        self.assertEqual(renderer.calls, [])


if __name__ == '__main__':
    unittest.main()
