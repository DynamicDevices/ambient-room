# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""One validated public colour receipt becomes one expiring decorative record."""
import datetime
import json

RAW_TOPIC = 'dd/ambient-room/input/cheerlightsRGB'
STATE_TOPIC = 'dd/ambient-room/v1/cheerlights/color/state'


def build_publisher(stop_at):
    if not isinstance(stop_at, str) or not stop_at.endswith('Z'):
        raise ValueError('explicit UTC trial cutoff required')
    parsed = datetime.datetime.fromisoformat(stop_at.replace('Z', '+00:00'))
    if parsed.isoformat(timespec='seconds').replace('+00:00', 'Z') != stop_at:
        raise ValueError('canonical UTC trial cutoff required')
    deadline = '{{ as_timestamp(utcnow()) < as_timestamp(' + json.dumps(stop_at) + ') }}'
    valid = "{{ trigger.payload is string and trigger.payload|length <= 64 and (trigger.payload|trim|regex_match('^#[a-fA-F0-9]{6}$')) }}"
    payload = ("{% set observed = utcnow().isoformat(timespec='milliseconds').replace('+00:00','Z') %}"
               "{% set expires = ((as_timestamp(observed)*1000)|round(0)|int) + 90000 %}"
               "{{ {'schema':1,'channel':'cheerlights.color','value':trigger.payload|trim|lower,"
               "'source':'cheerlights','observed_at':observed,'expires_at':expires} | to_json }}")
    return {'id': 'ambient_room_cheerlights_state_v1',
            'alias': 'Ambient Room CheerLights colour state',
            'description': 'Decorative only. Public MQTT receipt, not original colour-change time. No cached freshness renewal.',
            'initial_state': True, 'mode': 'restart',
            'triggers': [{'trigger': 'mqtt', 'topic': RAW_TOPIC, 'qos': 0}],
            'conditions': [{'condition': 'template', 'value_template': deadline},
                           {'condition': 'template', 'value_template': valid}],
            'actions': [{'condition': 'template', 'value_template': deadline},
                        {'condition': 'template', 'value_template': valid},
                        {'action': 'mqtt.publish', 'data': {
                            'topic': STATE_TOPIC, 'qos': 1, 'retain': True, 'payload': payload}}]}
