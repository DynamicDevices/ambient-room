# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Select preloaded holding images without changing encoder/audio ownership.

No network operations, retries, threads, logging of exception strings or
deadline handling. The caller retains its existing writer and shutdown guard.
"""


class HoldingFrameSource:
    def __init__(self, snapshot, render, reconnecting, unavailable):
        self.snapshot = snapshot
        self.render = render
        self.reconnecting = reconnecting
        self.unavailable = unavailable

    def frame(self, elapsed):
        try:
            state = self.snapshot(elapsed)
        except Exception:
            # Unknown observation, not an observed off or a renderer failure.
            return self.unavailable, 'unavailable'
        if not isinstance(state, str) or state not in ('on', 'off', 'unknown', 'unavailable'):
            return self.unavailable, 'unknown'
        if state in ('unknown', 'unavailable'):
            return self.unavailable, state
        try:
            result = self.render(state)
            if result is None:
                raise ValueError('missing rendered frame')
            return result, state
        except Exception:
            # Do not release an exception containing a secret or private state.
            return self.reconnecting, 'holding'
