# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Generate a read-only HA publisher candidate; never install or run it here.

Physical bindings are private input, explicitly confirmed by Alex. No household
bindings are shipped in source. CheerLights is a separate fixed-public-feed path,
not an HA sensor guessed from a household name.
"""
import datetime
import json
import re

CHANNELS = ('lights.tall', 'lights.small', 'lights.soldering', 'lights.ceiling',
            'monitors.working', 'monitors.soldering', 'outside.time', 'outside.weather',
            'printers.a1', 'printers.h2c', 'panda.presence', 'riley.presence',
            'heating.demand', 'heating.temperature', 'christmas.mode', 'wardrobe.door', 'scalextric.mode')
HELPERS = {
    'monitors.working': 'input_select.ambient_room_monitor_working',
    'monitors.soldering': 'input_select.ambient_room_monitor_soldering',
    'panda.presence': 'input_boolean.ambient_room_panda_present',
    'riley.presence': 'input_boolean.ambient_room_riley_present',
    'christmas.mode': 'input_boolean.ambient_room_christmas',
    'wardrobe.door': 'input_boolean.ambient_room_wardrobe_open',
    'scalextric.mode': 'input_boolean.ambient_room_scalextric',
}
ENTITY = re.compile(r'[a-z_]+\.[a-z0-9_]+')


def binding_for(channel, bindings):
    if channel in HELPERS:
        if channel in bindings:
            raise ValueError('Project manual helpers cannot be rebound')
        return {'entity_id': HELPERS[channel], 'confirmed': True}
    value = bindings.get(channel)
    if value is None:
        return None
    if (type(value) is not dict or set(value) - {'entity_id', 'confirmed', 'progress_entity_id', 'unit'}
            or value.get('confirmed') is not True):
        raise ValueError('Physical bindings require explicit confirmation')
    eid = value.get('entity_id')
    if not isinstance(eid, str) or not ENTITY.fullmatch(eid):
        raise ValueError('Invalid source entity')
    domains = ('light', 'switch') if channel.startswith('lights.') else (
        ('sun',) if channel == 'outside.time' else ('weather', 'sensor') if channel == 'outside.weather'
        else ('climate', 'binary_sensor') if channel == 'heating.demand'
        else ('sensor', 'climate') if channel == 'heating.temperature' else ('sensor',))
    if eid.split('.')[0] not in domains:
        raise ValueError('Unsupported source domain')
    if 'unit' in value and (channel != 'heating.temperature' or value['unit'] not in ('C', 'F')):
        raise ValueError('Invalid temperature unit binding')
    if 'progress_entity_id' in value:
        progress = value['progress_entity_id']
        if (not channel.startswith('printers.') or not isinstance(progress, str)
                or not ENTITY.fullmatch(progress) or not progress.startswith('sensor.')):
            raise ValueError('Invalid printer progress binding')
    return dict(value)


def observation_template(channel, binding):
    if channel not in CHANNELS:
        raise ValueError('Unsupported publisher channel')
    manual = channel in HELPERS
    lines = ["{% set observed = utcnow().isoformat(timespec='milliseconds').replace('+00:00','Z') %}",
             "{% set expires = ((as_timestamp(observed)*1000)|round(0)|int) + 90000 %}",
             "{% set v = 'unknown' %}"]
    eid = binding['entity_id'] if binding else None
    if eid:
        entity = json.dumps(eid)
        lines += ["{% set s = states(" + entity + ") %}",
                  "{% if s in ['unknown','unavailable'] %}{% set v = s %}{% else %}"]
        if channel.startswith('lights.') or channel in ('christmas.mode', 'scalextric.mode'):
            lines += ["{% if s in ['on','off'] %}{% set v = s %}{% endif %}"]
        elif channel.startswith('monitors.'):
            lines += ["{% if s in ['off','project','code','printing','music'] %}{% set v = s %}{% endif %}"]
        elif channel in ('panda.presence', 'riley.presence'):
            lines += ["{% if s in ['on','off'] %}{% set v = 'present' if s=='on' else 'absent' %}{% endif %}"]
        elif channel == 'wardrobe.door':
            lines += ["{% if s in ['on','off'] %}{% set v = 'open' if s=='on' else 'closed' %}{% endif %}"]
        elif channel == 'outside.time':
            lines += ["{% set e = state_attr(" + entity + ",'elevation') %}",
                      "{% if s in ['above_horizon','below_horizon'] and e is not boolean and is_number(e) %}",
                      "{% set v = 'day' if e|float > 6 else 'night' if e|float < -6 else 'dusk' %}{% endif %}"]
        elif channel == 'outside.weather':
            lines += ["{% set weather = {'sunny':'clear','clear-night':'clear','cloudy':'cloud','partlycloudy':'cloud','fog':'cloud','rainy':'rain','pouring':'rain','lightning':'storm','lightning-rainy':'storm'} %}",
                      "{% set v = weather.get(s,'unknown') %}"]
        elif channel.startswith('printers.'):
            lines += ["{% set phases = {'idle':'idle','running':'printing','printing':'printing','pause':'paused','paused':'paused','finish':'complete','finished':'complete','complete':'complete','failed':'fault','fault':'fault','error':'fault'} %}",
                      "{% set v = phases.get(s|lower,'unknown') %}"]
        elif channel == 'heating.demand':
            if eid.startswith('binary_sensor.'):
                lines += ["{% if s in ['on','off'] %}{% set v = s %}{% endif %}"]
            else:
                lines += ["{% set action = state_attr(" + entity + ",'hvac_action') %}",
                          "{% if s=='off' %}{% set v='off' %}{% elif action=='heating' %}{% set v='on' %}{% elif action in ['idle','off'] %}{% set v='off' %}{% endif %}"]
        elif channel == 'heating.temperature':
            temperature = "state_attr(" + entity + ",'current_temperature')" if eid.startswith('climate.') else 's'
            unit = json.dumps(binding['unit']) if 'unit' in binding else "state_attr(" + entity + ",'unit_of_measurement')"
            lines += ["{% set temperature = " + temperature + " %}{% set raw_unit = " + unit + " %}",
                      "{% set unit = 'C' if raw_unit in ['C','°C'] else 'F' if raw_unit in ['F','°F'] else none %}",
                      "{% if temperature is not boolean and is_number(temperature) and unit is not none %}{% set v = temperature|float %}{% endif %}"]
        lines += ['{% endif %}']
    fields = "{'schema':1,'channel':" + json.dumps(channel) + ",'value':v,'source':" + json.dumps('manual-helper' if manual else 'ha') + ",'observed_at':observed,'expires_at':expires}"
    lines += ['{% set p = ' + fields + ' %}']
    if eid and channel == 'heating.temperature':
        lines += ["{% if v is number %}{% set p = dict(p,unit=unit) %}{% endif %}"]
    if binding and 'progress_entity_id' in binding:
        lines += ['{% set progress = states(' + json.dumps(binding['progress_entity_id']) + ') %}',
                  "{% if v in ['printing','paused','complete'] and progress is not boolean and is_number(progress) and 0 <= progress|float <= 100 %}{% set p=dict(p,progress=progress|float) %}{% endif %}"]
    lines += ['{{ p | to_json }}']
    return ''.join(lines)


def build_publisher(bindings, stop_at=None, *, persistent=False, legacy_tall=False):
    """Prepare either an explicitly bounded trial or an explicit permanent candidate.

    Selecting persistent output is not permission to install it or remove a
    signed runtime cutoff. Record freshness remains bounded in both modes.
    legacy_tall keeps the accepted permanent lamp publisher as sole owner of
    its topic, while this separately identified candidate publishes the other
    sixteen channels. It does not adapt or duplicate the lamp payload.
    """
    if type(bindings) is not dict or set(bindings) - (set(CHANNELS) - set(HELPERS)):
        raise ValueError('Only requested physical channel bindings accepted')
    if type(persistent) is not bool or type(legacy_tall) is not bool:
        raise ValueError('Explicit publisher lifecycle required')
    if persistent:
        if stop_at is not None:
            raise ValueError('Permanent publication cannot also have a trial cutoff')
    else:
        if not isinstance(stop_at, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', stop_at):
            raise ValueError('Explicit UTC publisher deadline required for a trial')
        datetime.datetime.fromisoformat(stop_at.replace('Z', '+00:00'))
    resolved = {channel: binding_for(channel, bindings) for channel in CHANNELS}
    if legacy_tall:
        del resolved['lights.tall']
    entities = set()
    for binding in resolved.values():
        if binding:
            entities.add(binding['entity_id'])
            if binding.get('progress_entity_id'):
                entities.add(binding['progress_entity_id'])
    deadline = None if persistent else '{{ as_timestamp(utcnow()) < as_timestamp(' + json.dumps(stop_at) + ') }}'
    actions = []
    for channel, binding in resolved.items():
        # A trial's queued run must not rely on its admission-time cutoff check.
        # Permanent output has no calendar guard, but keeps wire freshness.
        if deadline is not None:
            actions.append({'condition': 'template', 'value_template': deadline})
        actions.append({'action': 'mqtt.publish', 'data': {
            'topic': 'dd/ambient-room/v1/' + channel.replace('.', '/', 1) + '/state',
            'qos': 1, 'retain': True, 'payload': observation_template(channel, binding)}})
    # One active run and one queued refresh. Values are read at action execution,
    # so a queued refresh sees the latest state rather than a captured event value.
    # Restart mode could continually cancel the latter channels in the batch.
    return {
        'id': 'ambient_room_components_state_v1' if legacy_tall else 'ambient_room_state_v1',
        'alias': 'Ambient room component state' if legacy_tall else 'Ambient room observed state',
        'description': ('Read-only room observation. Manual helpers are not sensed presence. '
                        + ('Continuous publication; ' if persistent else 'Fixed deadline; ')
                        + 'no home control.'),
        'initial_state': True, 'mode': 'queued', 'max': 2, 'max_exceeded': 'warning',
        'triggers': [{'trigger': 'homeassistant', 'event': 'start'},
                     {'trigger': 'state', 'entity_id': sorted(entities)},
                     {'trigger': 'time_pattern', 'seconds': '/30'},
                     {'trigger': 'mqtt', 'topic': 'homeassistant/status', 'payload': 'online'}],
        'conditions': [] if persistent else [{'condition': 'template', 'value_template': deadline}],
        'actions': actions,
    }


def build_persistent_lamp_publisher(binding):
    """Permanent source candidate compatible with the accepted lamp-only wire format.

    Alternative to the default full-room publisher, which uses the same topic
    with a different validated schema. May coexist with its explicit legacy_tall
    variant, which never writes that topic. No installation here.
    """
    source = binding_for('lights.tall', {'lights.tall': binding})
    if source is None:
        raise ValueError('A confirmed lamp source is required')
    entity = json.dumps(source['entity_id'])
    payload = ("{% set s = states(" + entity + ") %}"
               "{{ {'schema':1,'state':s if s in ['on','off','unknown','unavailable'] else 'unknown',"
               "'observed_at':utcnow().isoformat()} | to_json }}")
    return {
        'id': 'ambient_room_tall_lamp_state_v1', 'alias': 'Ambient room tall lamp state',
        'description': 'Continuous read-only lamp observation. No device actuation.',
        'initial_state': True, 'mode': 'queued', 'max': 2, 'max_exceeded': 'warning',
        'triggers': [{'trigger': 'homeassistant', 'event': 'start'},
                     {'trigger': 'state', 'entity_id': source['entity_id']},
                     {'trigger': 'time_pattern', 'seconds': '/30'},
                     {'trigger': 'mqtt', 'topic': 'homeassistant/status', 'payload': 'online'}],
        'conditions': [],
        'actions': [{'action': 'mqtt.publish', 'data': {
            'topic': 'dd/ambient-room/v1/lights/tall/state', 'qos': 1, 'retain': True,
            'payload': payload}}],
    }
