#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Systemd ExecCondition: a retry cannot revive an expired streaming trial."""
from datetime import datetime, timezone
import os


def restart_allowed(stop_at, *, now=None):
    if not isinstance(stop_at, str) or not 1 <= len(stop_at) <= 64:
        return False
    try:
        deadline = datetime.fromisoformat(stop_at.replace('Z', '+00:00'))
        current = datetime.now(timezone.utc) if now is None else now
        return (deadline.tzinfo is not None and current.tzinfo is not None
                and current < deadline)
    except (ValueError, TypeError, OverflowError):
        return False


if __name__ == '__main__':
    # Exit1 skips the start without marking it as a new failure/restart loop.
    # Do not log environment values or change the encoder's own deadline guard.
    raise SystemExit(0 if restart_allowed(os.environ.get('STOP_AT')) else 1)
