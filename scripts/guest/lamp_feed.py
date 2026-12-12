#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Exact-topic MQTT -> signed latest-only web state. No household commands."""
import datetime
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import queue
import re
import signal
import socket
import ssl
import threading
import time

from lamp_mqtt import LampSubscriber
from lamp_state import LampState
from room_mqtt import RoomSubscriber
from room_state import RoomState

HOST = 'ambient-feed.dynamicdevices.co.uk'
STOP_AT = datetime.datetime(2026, 12, 12, 0, 47, 12, tzinfo=datetime.timezone.utc).timestamp()


class PublisherConnection(http.client.HTTPSConnection):
    def __init__(self, context, addresses):
        super().__init__(HOST, timeout=.6, context=context)
        self.addresses = addresses
        self.next_address = 0

    def connect(self):
        # IPv4 matches the explicitly approved nftables destination set. TLS
        # still authenticates the fixed DNS host, never its resolved address.
        address = self.addresses[self.next_address % len(self.addresses)]
        self.next_address += 1
        raw = socket.create_connection((address, 443), timeout=.6)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=HOST)
        except BaseException:
            raw.close()
            raise


class LatestState(LampState):
    def __init__(self):
        super().__init__()
        self.pending = queue.Queue(maxsize=1)

    def accept(self, payload):
        if not super().accept(payload):
            return False
        with self.lock:
            instant = datetime.datetime.fromtimestamp(self.observed, datetime.timezone.utc)
            value = {'schema': 1, 'state': self.state, 'observed_at': instant.isoformat().replace('+00:00', 'Z')}
        try:
            self.pending.get_nowait()
        except queue.Empty:
            pass
        self.pending.put_nowait(value)
        return True


class LatestRoomState(RoomState):
    def __init__(self, **options):
        super().__init__(**options)
        self.pending = queue.Queue(maxsize=1)

    def connection(self, connected):
        super().connection(connected)
        try:
            self.pending.get_nowait()
        except queue.Empty:
            pass

    def accept(self, topic, payload):
        if not super().accept(topic, payload):
            return False
        try:
            self.pending.get_nowait()
        except queue.Empty:
            pass
        self.pending.put_nowait(self.snapshot())
        return True


def signed_body(value, key, now=None, *, room=False):
    body = json.dumps(value, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    stamp = str(int((time.time() if now is None else now) * 1000))
    signature = hmac.new(key.encode('ascii'), stamp.encode('ascii') + b'\n' + body, hashlib.sha256).hexdigest()
    return body, {'Content-Type': 'application/vnd.ambient-room.v1+json' if room else 'application/json',
                  'X-Ambient-Time': stamp, 'X-Ambient-Signature': signature}


def main():
    credentials = Path(os.environ['CREDENTIALS_DIRECTORY'])
    key = (credentials / 'publish-key').read_text().strip()
    password = (credentials / 'mqtt-password').read_text().strip()
    if not re.fullmatch('[a-f0-9]{64}', key):
        raise ValueError('Invalid publisher credential')
    mode = os.environ.get('AMBIENT_ROOM_FEED', '0')
    if mode not in ('0', '1'):
        raise ValueError('Invalid room feed mode')
    room = mode == '1'
    state = LatestRoomState() if room else LatestState()
    subscriber_type = RoomSubscriber if room else LampSubscriber
    options = {} if room else {'topic': 'dd/ambient-room/v1/lights/tall/state'}
    subscriber = subscriber_type(host='ambient-room-mqtt.internal', username='ambient_tall_lamp',
        password=password, ca_file='/opt/ambient-room/lamp-ca.crt', state=state, **options)
    stopped = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopped.set())
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    addresses = sorted({row[4][0] for row in socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)})
    connection = PublisherConnection(context, addresses)
    subscriber.start()
    print(('Room' if room else 'Lamp') + ' feed started; read-only exact-topic subscription', flush=True)
    pending = None
    try:
        while not stopped.is_set() and time.time() < STOP_AT:
            try:
                pending = state.pending.get(timeout=1 if pending is None else 0)
            except queue.Empty:
                if pending is None:
                    continue
            if room:
                # Retry from current connected state, not a local body retained
                # across an MQTT disconnect or replaced by a newer observation.
                pending = state.snapshot()
                if not pending['records']:
                    pending = None
                    continue
                observed = min(datetime.datetime.fromisoformat(row['observed_at'].replace('Z', '+00:00')).timestamp() for row in pending['records'])
            else:
                observed = datetime.datetime.fromisoformat(pending['observed_at'].replace('Z', '+00:00')).timestamp()
            if time.time() - observed > 90:
                pending = None
                continue
            body, headers = signed_body(pending, key, room=room)
            publish_started = time.monotonic()
            source_age_ms = round((time.time() - observed) * 1000)
            try:
                connection.request('POST', '/state', body=body, headers=headers)
                response = connection.getresponse()
                status = response.status
                response.read(1024)
                if status == 204:
                    print('Room state delivered' if room else 'Lamp state delivered: ' + pending['state'], flush=True)
                    print('Lamp timing: ' + json.dumps({'source_age_at_send_ms': source_age_ms,
                        'https_ms': round((time.monotonic() - publish_started) * 1000)}), flush=True)
                    pending = None
                elif status in (400, 409):
                    print('Lamp observation rejected; awaiting fresh source', flush=True)
                    pending = None
                else:
                    connection.close()
                    print('Room publish HTTP ' + str(status) if room else 'Lamp publish HTTP ' + str(status), flush=True)
                    stopped.wait(.1)
            except (OSError, http.client.HTTPException) as error:
                connection.close()
                print(('Room' if room else 'Lamp') + ' publish transport: ' + type(error).__name__, flush=True)
                stopped.wait(.1)
    finally:
        connection.close()
        subscriber.close()


if __name__ == '__main__':
    main()
