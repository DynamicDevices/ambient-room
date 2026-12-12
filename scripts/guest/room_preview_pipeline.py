# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""One-frame lookahead for the explicitly synthetic basic preview only.

No observation renewal, MQTT, credentials or encoder here. The supplied synthetic
observer owns sample creation. Each queued frame carries its actual input expiry.
"""
import copy
import math
import threading
import time


class PreviewFramePipeline:
    def __init__(self, render, snapshot, initial, image, *, synthetic_preview=False,
                 now=lambda: time.time()*1000):
        if synthetic_preview is not True or not all(callable(f) for f in (render, snapshot, now)):
            raise ValueError('explicit synthetic preview and owned renderer required')
        self.render, self.snapshot, self.now = render, snapshot, now
        self._condition = threading.Condition()
        self._closed, self._wanted, self._failure = False, None, None
        self._ready = (0, image, render.presentation_state, self._expiry(initial))
        self._expected = 0
        self.presentation_state = 'holding'
        self._thread = threading.Thread(target=self._work, name='ambient-preview-frame', daemon=True)
        self._thread.start()

    @staticmethod
    def _expiry(snapshot):
        records = snapshot['records']
        if not records:
            raise ValueError('fresh synthetic records required')
        return min(row['expires_at'] for row in records)

    def __call__(self, snapshot, observed_now, elapsed):
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError('exact next synthetic frame required')
        index = round(elapsed*20)
        if elapsed != index/20:
            raise ValueError('exact next synthetic frame required')
        with self._condition:
            if self._closed or index != self._expected:
                raise ValueError('pipeline cannot skip, restart or duplicate a frame')
            ready = self._condition.wait_for(
                lambda: self._ready is not None or self._failure is not None or self._closed, 2.)
            if not ready or self._closed or self._failure is not None:
                raise RuntimeError('preview preparation failed or exceeded its bound')
            received, image, state, expiry = self._ready
            if received != index or expiry <= self.now() or expiry <= observed_now:
                raise ValueError('queued synthetic image expired or is out of order')
            self._ready = None
            self.presentation_state = state
            self._expected += 1
            self._wanted = self._expected
            self._condition.notify_all()
            return image

    def _work(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._closed or self._wanted is not None)
                if self._closed:
                    return
                index, self._wanted = self._wanted, None
            try:
                snapshot = copy.deepcopy(self.snapshot())
                expiry = self._expiry(snapshot)
                image = self.render(snapshot, self.now(), index/20)
                state = self.render.presentation_state
                if state not in ('room', 'room-updating') or expiry <= self.now():
                    raise ValueError('prepared synthetic frame is not valid')
                result, failed = (index, image, state, expiry), False
            except Exception:
                result, failed = None, True
            with self._condition:
                if self._closed:
                    return
                self._ready, self._failure = result, failed or None
                self._condition.notify_all()
                if failed:
                    return

    def close(self):
        with self._condition:
            self._closed = True
            self._condition.notify_all()
        self._thread.join(2.)
        if self._thread.is_alive():
            raise RuntimeError('preview preparation did not stop within its bound')

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.close()
