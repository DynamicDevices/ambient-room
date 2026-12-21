#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite diagnostic framing/admission. No MQTT, credentials, mux or network.

The diagnostic peer supplies only snapshots it actually emitted from the
original reader. This module never fabricates source times or admits production.
"""
import hashlib
import json
import math
import struct
import errno
import os
import select
import stat

from room_state import MAX_SNAPSHOT_BYTES, TOPICS, record, unique

MAX_ENCODED_BYTES = 16 * 1024 * 1024
FRAME_US = 50000
NATIVE10_MODE = 'native-ten-minute-10fps'
MAX_LAG_MS = 2000


def qualification_limits(mode='diagnostic'):
    require(type(mode) is str and mode in ('diagnostic','ten-minute-qualification',NATIVE10_MODE),
            'known finite qualification mode required')
    if mode == NATIVE10_MODE:
        return {'mode':mode,'frames':6000,'video_bytes':450000000,'active_seconds':602,'guest_seconds':900}
    return ({'mode':mode,'frames':320,'video_bytes':MAX_ENCODED_BYTES,'active_seconds':16,'guest_seconds':180}
            if mode=='diagnostic' else
            {'mode':mode,'frames':12000,'video_bytes':450000000,'active_seconds':602,'guest_seconds':900})
VIDEO_FIELDS = frozenset(('schema', 'kind', 'sequence', 'pts_us', 'duration_us',
                          'keyframe', 'source_sha256', 'observation_sha256', 'payload_sha256'))


def frame_duration_us(mode='diagnostic'):
    qualification_limits(mode)
    return 100000 if mode == NATIVE10_MODE else FRAME_US


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def invalid_json_constant(value):
    raise ValueError('nonfinite JSON constant refused')


def digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def exact_read(stream, count):
    result = bytearray()
    while len(result) < count:
        chunk = stream.read(count - len(result))
        if not chunk:
            raise EOFError('closed or truncated transport')
        result.extend(chunk)
    return bytes(result)


class DeadlineFIFO:
    """Nonblocking, bounded FIFO I/O; remaining() also checks grant expiry."""
    def __init__(self, path, mode, remaining):
        require(mode in ('r', 'w'), 'FIFO direction required')
        self.remaining, self.fd, self.seen = remaining, None, False
        flags = (os.O_RDONLY if mode == 'r' else os.O_WRONLY) | os.O_NONBLOCK | os.O_NOFOLLOW
        while self.fd is None:
            remaining()
            try:
                self.fd = os.open(path, flags)
            except OSError as error:
                if mode != 'w' or error.errno != errno.ENXIO:
                    raise
                select.select([], [], [], min(.05, remaining()))
        if not stat.S_ISFIFO(os.fstat(self.fd).st_mode):
            self.close()
            raise ValueError('named FIFO required')

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def read(self, count):
        while True:
            self.remaining()
            try:
                data = os.read(self.fd, count)
                if data:
                    self.seen = True
                    return data
                if self.seen:
                    return b''
                # A reader may open before the first writer. Never confuse
                # this handshake with a closed/truncated established stream.
                select.select([], [], [], min(.05, self.remaining()))
            except BlockingIOError:
                select.select([self.fd], [], [], min(.05, self.remaining()))

    def write(self, data):
        while True:
            self.remaining()
            try:
                return os.write(self.fd, data)
            except BlockingIOError:
                select.select([], [self.fd], [], min(.05, self.remaining()))

    def flush(self):
        self.remaining()


def read_packet(stream):
    header_bytes, payload_bytes = struct.unpack('!II', exact_read(stream, 8))
    require(0 < header_bytes <= MAX_SNAPSHOT_BYTES and payload_bytes <= MAX_ENCODED_BYTES,
            'packet size exceeds existing guards')
    header = json.loads(exact_read(stream, header_bytes).decode('utf-8'), object_pairs_hook=unique,
                        parse_constant=invalid_json_constant)
    require(type(header) is dict, 'object header required')
    return header, exact_read(stream, payload_bytes)


def write_packet(stream, header, payload=b''):
    require(type(header) is dict and type(payload) is bytes and len(payload) <= MAX_ENCODED_BYTES,
            'bounded binary packet required')
    raw = json.dumps(header, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    require(0 < len(raw) <= MAX_SNAPSHOT_BYTES, 'header size exceeds room guard')
    for data in [struct.pack('!II', len(raw), len(payload)),raw,payload]:
        view=memoryview(data)
        while view:
            count=stream.write(view)
            require(type(count) is int and count>0,'closed packet writer')
            view=view[count:]
    stream.flush()


def video_batch(header, payload):
    require(type(header) is dict and set(header)=={'schema','kind','frames'}
            and type(header['schema']) is int and header['schema']==1
            and header['kind']=='video_batch' and type(header['frames']) is list
            and 0<len(header['frames'])<=4,'existing four-frame batch bound required')
    require(type(payload) is bytes and 0<len(payload)<=MAX_ENCODED_BYTES,'bounded batch payload required')
    frames=[];offset=0
    for entry in header['frames']:
        require(type(entry) is dict and set(entry)=={'header','bytes'}
                and type(entry['bytes']) is int and 0<entry['bytes']<=len(payload)-offset,
                'exact batch lengths required')
        require(type(entry['header']) is dict and set(entry['header'])==VIDEO_FIELDS,
                'exact individual video header required')
        size=entry['bytes'];frames.append((entry['header'],payload[offset:offset+size]));offset+=size
    require(offset==len(payload),'trailing batch bytes')
    return frames


def fresh_observation(raw, now_ms):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_SNAPSHOT_BYTES and finite(now_ms),
            'bounded original observation required')
    snapshot = json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=invalid_json_constant)
    require(type(snapshot) is dict and set(snapshot) == {'schema', 'records'}
            and type(snapshot['schema']) is int and snapshot['schema'] == 1
            and type(snapshot['records']) is list and len(snapshot['records']) in (len(TOPICS)-1, len(TOPICS)),
            'complete required channel snapshot required')
    seen = set()
    for row in snapshot['records']:
        checked = record(row, now_ms)
        require(checked is not None and checked['channel'] not in seen, 'invalid or duplicate room record')
        require(checked['expires_at'] > now_ms, 'expired original observation')
        seen.add(checked['channel'])
    require(seen in (set(TOPICS), set(TOPICS)-{'cheerlights.color'}), 'original required channel mapping changed')
    return snapshot


class VideoReceiver:
    def __init__(self, source_sha, origin_mono, mode='diagnostic'):
        require(digest(source_sha) and finite(origin_mono), 'exact source and monotonic origin required')
        self.source_sha, self.origin_mono = source_sha, origin_mono
        self.limits=qualification_limits(mode)
        self.observations, self.sequence, self.bytes = {}, 0, 0
        self.watermarks = {}
        self.failed, self.ended = False, False

    def remember(self, original_bytes, now_ms):
        require(not self.failed and not self.ended, 'receiver failed or ended')
        fresh_observation(original_bytes, now_ms)
        key = sha(original_bytes)
        if self.limits['mode']!='diagnostic' and key not in self.observations and len(self.observations)>=4:
            # Only four in-flight observations; retain all channel watermarks.
            del self.observations[next(iter(self.observations))]
        require(key in self.observations or len(self.observations) < 320,
                'finite original320-frame diagnostic exceeded')
        self.observations[key] = original_bytes
        return key

    def admit(self, header, payload, *, now_ms, mono, connected):
        require(not self.failed and not self.ended, 'receiver failed or ended')
        try:
            require(connected is True, 'original observer disconnected')
            require(type(header) is dict and set(header) == VIDEO_FIELDS, 'exact video header required')
            require(type(header['schema']) is int and header['schema'] == 1 and header['kind'] == 'video'
                    and header['source_sha256'] == self.source_sha, 'renderer/source binding mismatch')
            require(type(header['sequence']) is int and header['sequence'] == self.sequence
                    and self.sequence < self.limits['frames'], 'missing or reordered frame')
            require(type(header['pts_us']) is int and type(header['duration_us']) is int
                    and header['pts_us'] == self.sequence * frame_duration_us(self.limits['mode'])
                    and header['duration_us'] == frame_duration_us(self.limits['mode']),
                    'signed-profile timestamps required')
            require(type(header['keyframe']) is bool and (self.sequence != 0 or header['keyframe']),
                    'initial keyframe required')
            require(type(payload) is bytes and 0<len(payload)<=MAX_ENCODED_BYTES and self.bytes + len(payload) <= self.limits['video_bytes'],
                    'encoded reply overflow')
            require(digest(header['payload_sha256']) and sha(payload) == header['payload_sha256'],
                    'encoded payload identity mismatch')
            key = header['observation_sha256']
            require(digest(key) and key in self.observations, 'observation was not emitted by this reader')
            snapshot = fresh_observation(self.observations[key], now_ms)
            for row in snapshot['records']:
                before = self.watermarks.get(row['channel'])
                require(before is None or row['observed_at'] > before['observed_at']
                        or row['observed_at'] == before['observed_at'] and row == before,
                        'regressing or conflicting source observation')
            require(finite(mono) and mono >= self.origin_mono, 'monotonic clock discontinuity')
            lag = (mono - self.origin_mono) * 1000 - self.sequence * frame_duration_us(self.limits['mode']) / 1000
            require(self.limits['mode']=='diagnostic' or mono-self.origin_mono<=self.limits['active_seconds'],
                    'finite active deadline exceeded')
            require(0 <= lag <= MAX_LAG_MS, 'future or late video frame')
            for row in snapshot['records']:
                self.watermarks[row['channel']] = dict(row)
            self.sequence += 1
            self.bytes += len(payload)
            return {'sequence': header['sequence'], 'pts_us': header['pts_us'], 'lag_ms': lag}
        except Exception:
            self.failed = True
            raise

    def finish(self, expected_frames):
        self.ended = True
        require(not self.failed and type(expected_frames) is int and 0 < expected_frames <= self.limits['frames']
                and self.sequence == expected_frames, 'incomplete or failed video')
        return {'frames': self.sequence, 'bytes': self.bytes}
