# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""One event-driven lighting worker and one replaceable pending request.

No device/network operations or agent monitoring. Selection never labels a
previous generation current. Deadlines are caller-derived monotonic freshness,
not manufactured source observations. This prepares reference-pose lighting and
can hand a committed read-only radiance snapshot to the separate motion writer.
"""
from dataclasses import dataclass
import math
import threading
import time

import numpy as np

from room_light_response import response_weights
from room_light_incremental import ReferenceLighting


@dataclass(frozen=True)
class LightingRequest:
    version: int
    mask: int
    color: str
    valid_until: float


@dataclass(frozen=True)
class PreparedLighting:
    request: LightingRequest
    image: np.ndarray
    completed_at: float
    reference: ReferenceLighting | None = None


@dataclass(frozen=True)
class LightingSelection:
    frame: PreparedLighting | None
    requested: LightingRequest | None
    current: bool
    failure: str | None


class LatestLightingPreparer:
    def __init__(self, response, *, clock=time.monotonic):
        if not callable(getattr(response, 'render', None)) or not callable(clock):
            raise ValueError('trusted renderer and monotonic clock required')
        self.response, self.clock = response, clock
        self._condition = threading.Condition()
        self._desired = self._ready = self._thread = None
        self._closed, self._attempted, self._version = False, 0, 0
        self._failure = None
        self._counts = dict(started=0, published=0, superseded=0, expired=0, failed=0)

    def start(self):
        with self._condition:
            if self._closed or self._thread is not None:
                raise RuntimeError('preparer already started or closed')
            self._thread = threading.Thread(target=self._run, name='ambient-light-prepare', daemon=True)
            self._thread.start()

    def request(self, mask, color, *, valid_until):
        response_weights(mask, color)  # Only bounded typed model parameters.
        if type(valid_until) not in (int, float) or not math.isfinite(valid_until):
            raise ValueError('finite caller-derived monotonic freshness required')
        color = color.lower()
        with self._condition:
            if self._closed:
                raise RuntimeError('preparer is closed')
            previous = self._desired
            if (previous is None or (previous.mask, previous.color) != (mask, color)
                    or previous.valid_until <= self.clock() < valid_until):
                self._version += 1
                self._failure = None
            self._desired = LightingRequest(self._version, mask, color, valid_until)
            # A fresh acknowledgement of the same state updates validity, not
            # its generation; it must not endlessly cancel its own preparation.
            if self._ready is not None and self._ready.request.version == self._version:
                self._ready = PreparedLighting(self._desired, self._ready.image, self._ready.completed_at, self._ready.reference)
            self._condition.notify_all()
            return self._version

    def selection(self):
        with self._condition:
            return self._selection()

    def _selection(self):
        now = self.clock()
        ready = self._ready
        # An expired desired snapshot invalidates even a still-cached prior
        # image. Never extend source freshness because a worker is busy.
        if (self._closed or self._desired is None or self._desired.valid_until <= now
                or ready is not None and ready.request.valid_until <= now):
            ready = None
        current = ready is not None and ready.request.version == self._desired.version
        return LightingSelection(ready, self._desired, current, self._failure)

    def wait_current(self, timeout):
        """Startup/test wait only; the frame-writing path uses selection()."""
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite nonnegative startup wait required')
        with self._condition:
            self._condition.wait_for(lambda: self._closed or self._failure is not None or self._selection().current, timeout)
            return self._selection()

    def counts(self):
        with self._condition:
            return dict(self._counts)

    def close(self, timeout):
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite nonnegative shutdown wait required')
        with self._condition:
            self._closed = True
            self._condition.notify_all()
            thread = self._thread
        if thread is not None:
            thread.join(timeout)
            if thread.is_alive():
                raise RuntimeError('preparer did not stop within caller deadline')

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._closed or self._desired is not None and self._desired.version != self._attempted)
                if self._closed:
                    return
                request = self._desired
                self._attempted = request.version
                if request.valid_until <= self.clock():
                    self._counts['expired'] += 1
                    self._condition.notify_all()
                    continue
                self._counts['started'] += 1
            try:
                image = self.response.render(request.mask, request.color)
                if (not isinstance(image, np.ndarray) or image.dtype != np.uint8
                        or image.shape != (self.response.height, self.response.width, 3) or image.flags.writeable):
                    raise ValueError('independent immutable RGB result required')
                snapshot = getattr(self.response, 'snapshot', None)
                reference = snapshot() if callable(snapshot) else None
                if reference is not None and (type(reference) is not ReferenceLighting or reference.image is not image
                        or reference.weights != response_weights(request.mask, request.color).astype(np.float64).tobytes()
                        or reference.linear.shape != image.shape or reference.linear.dtype != np.float64
                        or reference.linear.flags.writeable):
                    raise ValueError('matching committed reference snapshot required')
                failure = False
            except Exception:
                # Do not expose paths, credentials or arbitrary exception text.
                image, failure = None, True
            with self._condition:
                if self._closed:
                    return
                latest = self._desired
                if latest.version != request.version:
                    self._counts['superseded'] += 1
                elif latest.valid_until <= self.clock():
                    self._counts['expired'] += 1
                elif failure:
                    self._counts['failed'] += 1
                    self._failure = 'render-failed'
                else:
                    self._ready = PreparedLighting(latest, image, self.clock(), reference)
                    self._counts['published'] += 1
                    self._failure = None
                self._condition.notify_all()
