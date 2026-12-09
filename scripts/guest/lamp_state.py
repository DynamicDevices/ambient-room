#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""One read-only lamp signal. No household identifiers, credentials or control."""
import datetime
import json
import math
import threading
import time


class LampState:
    def __init__(self, *, max_age=90.0, now=time.time, monotonic=time.monotonic):
        if not math.isfinite(max_age) or not 1 <= max_age <= 300:
            raise ValueError("invalid state age")
        self.max_age = max_age
        self.now, self.monotonic = now, monotonic
        self.lock = threading.Lock()
        self.connected = False
        self.state = "unknown"
        self.observed = None
        self.received = None

    def connection(self, connected):
        with self.lock:
            self.connected = bool(connected)
            # A reconnect must re-establish state, not reuse an old in-memory on.
            self.state, self.observed, self.received = "unknown", None, None

    def accept(self, payload):
        try:
            if not isinstance(payload, bytes) or not 1 <= len(payload) <= 1024:
                return False
            def unique(items):
                result = {}
                for key, value in items:
                    if key in result:
                        raise ValueError("duplicate field")
                    result[key] = value
                return result
            message = json.loads(payload.decode("utf-8"), object_pairs_hook=unique)
            if not isinstance(message, dict) or set(message) != {"schema", "state", "observed_at"}:
                return False
            if type(message["schema"]) is not int or message["schema"] != 1:
                return False
            state = message["state"]
            if state not in ("on", "off", "unknown", "unavailable"):
                return False
            stamp = message["observed_at"]
            if not isinstance(stamp, str) or not 1 <= len(stamp) <= 40:
                return False
            instant = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if instant.tzinfo is None:
                return False
            observed = instant.timestamp()
            age = self.now() - observed
            if not math.isfinite(age) or age < -5 or age > self.max_age:
                return False
            with self.lock:
                if not self.connected or (self.observed is not None and observed <= self.observed):
                    return False
                self.state, self.observed, self.received = state, observed, self.monotonic()
            return True
        except (ValueError, TypeError, UnicodeError, OverflowError):
            return False

    def snapshot(self):
        with self.lock:
            if (not self.connected or self.observed is None or self.received is None
                    or self.now() - self.observed > self.max_age
                    or self.monotonic() - self.received > self.max_age):
                return "unknown"
            return self.state
