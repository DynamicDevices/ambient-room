#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""TLS read-only subscriber for the fixed eighteen room topics. No wildcard."""
from lamp_mqtt import LampSubscriber
from room_state import RoomState, TOPICS


class RoomSubscriber(LampSubscriber):
    def __init__(self, *, host, username, password, ca_file=None, client=None, state=None):
        self.topics = tuple(TOPICS.values())
        super().__init__(host=host, username=username, password=password, topic=TOPICS['lights.tall'],
                         ca_file=ca_file, client=client, state=state if state is not None else RoomState())

    def _connect(self, client, userdata, flags, result):
        self.state.connection(False)
        self.subscription_id = None
        if int(result) == 0:
            code, mid = client.subscribe([(topic, 1) for topic in self.topics])
            if code == 0:
                self.subscription_id = mid

    def _subscribed(self, client, userdata, mid, granted_qos):
        self.state.connection(mid == self.subscription_id and len(granted_qos) == len(self.topics)
                              and all(qos in (0, 1) for qos in granted_qos))

    def _message(self, client, userdata, message):
        if message.topic in self.topics:
            self.state.accept(message.topic, message.payload)
