#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Bounded room observations. No household bindings, credentials or control."""
import copy
import datetime
import json
import math
import re
import threading
import time

MAX_AGE = 90000
MAX_RECORD_BYTES = 1024
MAX_SNAPSHOT_BYTES = 16384
UNKNOWN = ('unknown', 'unavailable')
POWER = ('on', 'off') + UNKNOWN
DISPLAY = ('off', 'project', 'code', 'printing', 'music') + UNKNOWN
PRINTER = ('idle', 'printing', 'paused', 'complete', 'fault') + UNKNOWN
VALUES = {
    'lights.tall': POWER, 'lights.small': POWER, 'lights.soldering': POWER, 'lights.ceiling': POWER,
    'monitors.working': DISPLAY, 'monitors.soldering': DISPLAY,
    'outside.time': ('day', 'dusk', 'night') + UNKNOWN,
    'outside.weather': ('clear', 'cloud', 'rain', 'storm') + UNKNOWN,
    'printers.a1': PRINTER, 'printers.h2c': PRINTER,
    'panda.presence': ('present', 'absent') + UNKNOWN,
    'riley.presence': ('present', 'absent') + UNKNOWN,
    'heating.demand': POWER, 'heating.temperature': UNKNOWN,
    'christmas.mode': POWER, 'wardrobe.door': ('open', 'closed') + UNKNOWN,
    'scalextric.mode': POWER, 'cheerlights.color': UNKNOWN,
}
MANUAL = frozenset(('monitors.working', 'monitors.soldering', 'panda.presence', 'riley.presence',
                    'christmas.mode', 'wardrobe.door', 'scalextric.mode'))
TOPICS = {channel: 'dd/ambient-room/v1/' + channel.replace('.', '/', 1) + '/state' for channel in VALUES}
CHANNELS = {topic: channel for channel, topic in TOPICS.items()}
FIELDS = frozenset(('schema', 'channel', 'value', 'source', 'observed_at', 'expires_at', 'progress', 'unit'))


def source(channel):
    return 'manual-helper' if channel in MANUAL else 'cheerlights' if channel == 'cheerlights.color' else 'ha'


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate field')
        result[key] = value
    return result


def milliseconds(stamp):
    if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z', stamp):
        raise ValueError('canonical UTC milliseconds required')
    instant = datetime.datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    if instant.isoformat(timespec='milliseconds').replace('+00:00', 'Z') != stamp:
        raise ValueError('invalid timestamp')
    return round(instant.timestamp() * 1000)


def record(value, now=None):
    """Equivalent to the JS wire contract; stale records remain parseable."""
    now = time.time() * 1000 if now is None else now
    try:
        if (not finite(now) or type(value) is not dict or set(value) - FIELDS
                or not finite(value.get('schema')) or value['schema'] != 1
                or value.get('channel') not in VALUES):
            return None
        channel = value['channel']
        if value.get('source') != source(channel):
            return None
        if len(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()) > MAX_RECORD_BYTES:
            return None
        at = milliseconds(value.get('observed_at'))
        if at > now + 5000 or not finite(value.get('expires_at')) or value['expires_at'] != at + MAX_AGE:
            return None
        state = value.get('value')
        if channel == 'heating.temperature':
            valid = finite(state) or state in UNKNOWN
        elif channel == 'cheerlights.color':
            valid = isinstance(state, str) and (bool(re.fullmatch(r'#[a-fA-F0-9]{6}', state)) or state in UNKNOWN)
        else:
            valid = isinstance(state, str) and state in VALUES[channel]
        if not valid:
            return None
        if 'unit' in value and (channel != 'heating.temperature' or value['unit'] not in ('C', 'F')):
            return None
        if channel == 'heating.temperature' and finite(state) and 'unit' not in value:
            return None
        if 'progress' in value and (not channel.startswith('printers.')
                                   or not finite(value['progress']) or not 0 <= value['progress'] <= 100):
            return None
        return copy.deepcopy(value)
    except (ValueError, TypeError, OverflowError):
        return None


def decode(topic, payload, now=None):
    """Topic and record channel must agree. Legacy tall payloads are explicit."""
    if topic not in CHANNELS or not isinstance(payload, bytes) or not 1 <= len(payload) <= MAX_RECORD_BYTES:
        return None
    try:
        value = json.loads(payload.decode('utf-8'), object_pairs_hook=unique)
        if topic == TOPICS['lights.tall'] and type(value) is dict and set(value) == {'schema', 'state', 'observed_at'}:
            if not finite(value['schema']) or value['schema'] != 1 or value['state'] not in POWER:
                return None
            stamp = value['observed_at']
            if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|\+00:00)', stamp):
                return None
            instant = datetime.datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            canonical = instant.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
            value = {'schema': 1, 'channel': 'lights.tall', 'value': value['state'], 'source': 'ha',
                     'observed_at': canonical, 'expires_at': milliseconds(canonical) + MAX_AGE}
        parsed = record(value, now)
        return parsed if parsed and parsed['channel'] == CHANNELS[topic] else None
    except (ValueError, TypeError, OverflowError, UnicodeDecodeError):
        return None


class RoomState:
    def __init__(self, *, now=lambda: time.time() * 1000, monotonic=time.monotonic):
        self.now, self.monotonic = now, monotonic
        self.lock = threading.RLock()
        self.connected = False
        self.current, self.watermarks, self.received = {}, {}, {}

    def connection(self, connected):
        with self.lock:
            self.connected = bool(connected)
            self.current.clear()
            self.received.clear()

    def accept(self, topic, payload):
        now = self.now()
        value = decode(topic, payload, now)
        if not value or value['expires_at'] <= now:
            return False
        with self.lock:
            if not self.connected:
                return False
            channel = value['channel']
            before = self.watermarks.get(channel)
            if before and (value['observed_at'] < before['observed_at']
                           or value['observed_at'] == before['observed_at'] and value != before):
                return False
            self.current[channel] = value
            self.watermarks[channel] = copy.deepcopy(value)
            self.received[channel] = (self.monotonic(), max(0, now - milliseconds(value['observed_at'])))
            return True

    def snapshot(self):
        """Only original fresh observations; never renew a source timestamp."""
        with self.lock:
            now, monotonic = self.now(), self.monotonic()
            records = []
            if self.connected:
                for channel, value in self.current.items():
                    received, age = self.received[channel]
                    if value['expires_at'] > now and age + (monotonic - received) * 1000 < MAX_AGE:
                        records.append(copy.deepcopy(value))
            result = {'schema': 1, 'records': records}
            if len(json.dumps(result, separators=(',', ':'), ensure_ascii=False).encode()) > MAX_SNAPSHOT_BYTES:
                raise ValueError('room snapshot exceeds contract')
            return result

    def effective(self):
        fresh = {row['channel']: row for row in self.snapshot()['records']}
        return {channel: fresh.get(channel, {'channel': channel, 'value': 'unknown', 'source': source(channel)}) for channel in VALUES}
