#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""One TLS MQTT subscription. No publishing or household-control operations."""
import re
import os
import secrets
import ssl

from lamp_state import LampState


class LampSubscriber:
    def __init__(self, *, host, username, password, topic, ca_file=None, client=None, state=None):
        # A DNS name is essential: the socket must validate the broker identity.
        if (not isinstance(host, str) or len(host) > 253
                or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", host)
                or "." not in host or re.fullmatch(r"[0-9.]+", host)):
            raise ValueError("TLS broker DNS name required")
        if not isinstance(topic, str) or not re.fullmatch(r"[a-zA-Z0-9/_-]{1,200}", topic):
            raise ValueError("one exact topic required")
        if not isinstance(username, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", username):
            raise ValueError("invalid subscriber identity")
        if not isinstance(password, str) or not 24 <= len(password) <= 256 or any(ord(c) < 33 or ord(c) > 126 for c in password):
            raise ValueError("invalid subscriber credential")
        if ca_file is not None and (not isinstance(ca_file, str) or not os.path.isabs(ca_file) or '\x00' in ca_file):
            raise ValueError("absolute scoped CA file required")
        if client is None:
            import paho.mqtt.client as mqtt
            options = {"client_id": "ambient-lamp-" + secrets.token_hex(5), "clean_session": True}
            # Ubuntu's pinned distro version uses v1; retain that explicit API
            # if deployed with a newer version as well.
            if hasattr(mqtt, "CallbackAPIVersion"):
                options["callback_api_version"] = mqtt.CallbackAPIVersion.VERSION1
            client = mqtt.Client(**options)
        self.client, self.state = client, state if state is not None else LampState()
        self.host, self.topic, self.subscription_id = host, topic, None
        self.running = False
        client.username_pw_set(username, password)
        # A supplied CA is scoped to this client context; never modify system
        # roots or combine it with unrelated anchors. Missing/bad files fail.
        context = ssl.create_default_context(cafile=ca_file)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        client.tls_set_context(context)
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.on_connect, client.on_disconnect = self._connect, self._disconnect
        client.on_subscribe, client.on_message = self._subscribed, self._message

    def _connect(self, client, userdata, flags, result):
        self.state.connection(False)
        self.subscription_id = None
        if int(result) != 0:
            return
        code, mid = client.subscribe(self.topic, qos=1)
        if code == 0:
            self.subscription_id = mid

    def _subscribed(self, client, userdata, mid, granted_qos):
        if mid == self.subscription_id and len(granted_qos) == 1 and granted_qos[0] in (0, 1):
            self.state.connection(True)
        else:
            self.state.connection(False)

    def _disconnect(self, client, userdata, result):
        self.subscription_id = None
        self.state.connection(False)

    def _message(self, client, userdata, message):
        if message.topic == self.topic:
            self.state.accept(message.payload)

    def start(self):
        if self.running:
            raise RuntimeError("subscriber already started")
        self.state.connection(False)
        # Own cleanup before either call: loop_start can fail after partially
        # creating its thread. A failed start must not leave a second consumer.
        self.running = True
        try:
            self.client.connect_async(self.host, 8883, keepalive=30)
            self.client.loop_start()
        except Exception:
            try:
                self.close()
            except Exception:
                # Preserve the startup failure, never client exception text in
                # logs. close() still attempts loop_stop if disconnect fails.
                pass
            raise

    def close(self):
        self.state.connection(False)
        if self.running:
            try:
                self.client.disconnect()
            finally:
                try:
                    self.client.loop_stop()
                finally:
                    self.running = False
                    self.subscription_id = None
                    # The network thread may have delivered its last callback
                    # while joining. No fresh observation survives shutdown.
                    self.state.connection(False)

    def snapshot(self):
        return self.state.snapshot()
