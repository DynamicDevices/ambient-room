# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""Prepare exact native bridge rules without logging credential-bearing config."""
import re

from guest.room_state import TOPICS


def expand_private_bridge(original):
    if not isinstance(original, str) or not original.endswith('\n'):
        raise ValueError('complete existing bridge required')
    rules = [line.strip() for line in original.splitlines() if line.strip().startswith('topic ')]
    allowed = {'topic ' + topic + ' out 1' for topic in TOPICS.values()}
    tall = 'topic ' + TOPICS['lights.tall'] + ' out 1'
    if (tall not in rules or len(rules) != len(set(rules))
            or not set(rules).issubset(allowed)):
        raise ValueError('unexpected private bridge topic rules')
    # Preserve the exact TLS, credentials and existing legacy tall rule bytes.
    return original + ''.join('topic ' + topic + ' out 1\n' for topic in TOPICS.values()
                              if 'topic ' + topic + ' out 1' not in rules)


def public_bridge(client_suffix):
    if not isinstance(client_suffix, str) or not re.fullmatch('[a-f0-9]{12}', client_suffix):
        raise ValueError('unique anonymous connection suffix required')
    return ('connection ambient-public-cheerlights-v1\n'
            'address mqtt.cheerlights.com:1883\n'
            'remote_clientid ambient-colour-' + client_suffix + '\n'
            'local_clientid ambient-public-colour-v1\n'
            'bridge_protocol_version mqttv311\n'
            'try_private false\nnotifications false\ncleansession true\n'
            'start_type automatic\nrestart_timeout 5 30\n'
            'topic cheerlightsRGB in 0 dd/ambient-room/input/\n')
