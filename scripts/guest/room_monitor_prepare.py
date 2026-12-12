# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Off-writer preparation for an explicitly admitted monitor region.

One running request and one replaceable desired request; no timer or polling.
The caller owns the region and must stop this worker before closing it. This
does not extend the region's source/context/phase admission.
"""
import copy
from dataclasses import dataclass
import math
import threading
import time

from room_compositor import render_plan


@dataclass(frozen=True)
class MonitorRequest:
    version: int
    key: bytes
    snapshot: dict
    observed_now: float
    elapsed: float
    valid_until: float


class MonitorLightingPreparer:
    def __init__(self, region, *, clock=time.monotonic):
        if not callable(clock) or not callable(getattr(region, 'prepare', None)):
            raise ValueError('admitted monitor region and monotonic clock required')
        self.region, self.clock = region, clock
        self._condition = threading.Condition()
        self._thread = self._desired = self._ready = None
        self._version = self._attempted = 0
        self._closed = False
        self._failure = None

    def start(self):
        with self._condition:
            if self._closed or self._thread is not None:
                raise RuntimeError('monitor preparer cannot restart')
            self._thread = threading.Thread(target=self._run, name='ambient-monitor-prepare', daemon=True)
            try:self._thread.start()
            except Exception:
                if self._thread.ident is None:self._thread=None
                raise
        return self

    def request(self, snapshot, now, elapsed):
        # Detach the accepted observation before either thread can use it.
        state = copy.deepcopy(snapshot)
        with self._condition:
            if self._closed or self._thread is None:
                raise RuntimeError('monitor preparer is not active')
            try:
                key = self.region._weights(state, now, elapsed).tobytes()
                plan = render_plan(state, now)
                deadlines = [row['expires_at'] for row in plan['observations'].values()
                             if 'expires_at' in row]
                remaining = (min(deadlines) - now) / 1000 if deadlines else 0
                if not math.isfinite(remaining) or remaining <= 0:
                    raise ValueError('fresh monitor observations required')
            except Exception:
                self._desired = self._ready = None
                self._version += 1
                self._condition.notify_all()
                raise
            previous = self._desired
            instant = self.clock()
            if previous is None or previous.key != key or previous.valid_until <= instant:
                self._version += 1
                self._failure = None
            self._desired = MonitorRequest(self._version, key, state, now, elapsed, instant + remaining)
            self._condition.notify_all()
            return self._version

    def selection(self):
        """Return current immutable lighting or None; never wait for preparation."""
        with self._condition:
            return self._selection()

    def _selection(self):
        desired = self._desired
        if (self._closed or desired is None or desired.valid_until <= self.clock()
                or self._ready is None or self._ready[0] != desired.version):
            return None
        return self._ready[1]

    @property
    def failure(self):
        with self._condition:
            return self._failure

    def wait_current(self, timeout):
        """Finite startup/test wait, never used by the paced frame writer."""
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite startup wait required')
        with self._condition:
            self._condition.wait_for(lambda: self._closed or self._selection() is not None
                                    or self._failure is not None, timeout)
            return self._selection()

    def close(self, *, timeout=2.):
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite shutdown wait required')
        with self._condition:
            self._closed = True
            self._desired = self._ready = None
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)
            if self._thread.is_alive():
                raise RuntimeError('monitor preparation still owns region; do not close region')

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._closed or self._desired is not None
                                         and self._desired.version != self._attempted)
                if self._closed:
                    return
                request = self._desired
                self._attempted = request.version
                if request.valid_until <= self.clock():
                    continue
            try:
                prepared = self.region.prepare(request.snapshot, request.observed_now, request.elapsed)
                if prepared.weights != request.key:
                    raise ValueError('prepared response does not match request')
                failed = False
            except Exception:
                prepared, failed = None, True
            with self._condition:
                desired = self._desired
                if (not self._closed and desired is not None and desired.version == request.version
                        and desired.valid_until > self.clock()):
                    if failed:
                        self._failure = 'monitor-preparation-failed'
                    else:
                        self._ready = (desired.version, prepared)
                        self._failure = None
                self._condition.notify_all()
