# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
import json
import math
from pathlib import Path
import sys
import unittest

import jinja2

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(ROOT/'scripts/guest'))
from ha_room_publisher import build_publisher, HELPERS, CHANNELS
from room_state import record, TOPICS

NOW=datetime.datetime(2026,12,10,8,0,0,123456,tzinfo=datetime.timezone.utc)
AT=NOW.timestamp()*1000
DEADLINE='2026-12-12T01:39:00Z'


def render(channel, state='unknown', attrs=None, binding=None, extra_states=None):
    binding=binding or ({'entity_id':'sensor.example','confirmed':True} if channel.startswith('printers.') else
       {'entity_id':'climate.example','confirmed':True} if channel=='heating.demand' else
       {'entity_id':'sun.example','confirmed':True} if channel=='outside.time' else
       {'entity_id':'weather.example','confirmed':True} if channel=='outside.weather' else
       {'entity_id':'sensor.example','confirmed':True} if channel=='heating.temperature' else
       {'entity_id':'light.example','confirmed':True})
    bindings={} if channel in HELPERS else {channel:binding}
    automation=build_publisher(bindings,DEADLINE)
    action=next(x for x in automation['actions'] if x.get('data',{}).get('topic')==TOPICS[channel])
    states={binding['entity_id']:state,**(extra_states or {})}
    if channel in HELPERS: states[HELPERS[channel]]=state
    env=jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.filters['to_json']=lambda value:json.dumps(value,separators=(',',':'),allow_nan=False)
    def number(value):
        if isinstance(value,bool): return False
        try: return math.isfinite(float(value))
        except (ValueError,TypeError): return False
    env.globals.update(states=lambda eid:states.get(eid,'unknown'),state_attr=lambda eid,key:(attrs or {}).get(key),
       utcnow=lambda:NOW,as_timestamp=lambda value:datetime.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp(),is_number=number)
    result=json.loads(env.from_string(action['data']['payload']).render())
    assert record(result,AT),result
    return result


class PublisherTests(unittest.TestCase):
    def test_components_can_preserve_the_permanent_legacy_lamp_topic(self):
        bindings={'lights.tall':{'entity_id':'light.fixture_tall','confirmed':True},
                  'lights.small':{'entity_id':'switch.fixture_small','confirmed':True}}
        config=build_publisher(bindings,DEADLINE,legacy_tall=True)
        publications=[action for action in config['actions'] if action.get('action')=='mqtt.publish']
        self.assertEqual(len(publications),16)
        self.assertEqual({action['data']['topic'] for action in publications},
                         set(TOPICS.values())-{TOPICS['cheerlights.color'],TOPICS['lights.tall']})
        self.assertEqual(config['id'],'ambient_room_components_state_v1')
        self.assertNotEqual(config['id'],build_publisher({},DEADLINE)['id'])
        self.assertNotIn('light.fixture_tall',config['triggers'][1]['entity_id'])
        self.assertIn('switch.fixture_small',config['triggers'][1]['entity_id'])
        self.assertEqual(len(config['actions']),32)
        self.assertTrue(all(action['condition']=='template' for action in config['actions'][::2]))
        self.assertTrue(all(DEADLINE in action['value_template'] for action in config['actions'][::2]))
        self.assertEqual((config['mode'],config['max']),('queued',2))
        with self.assertRaises(ValueError):build_publisher({},DEADLINE,legacy_tall=1)

    def test_candidate_only_publishes_exact_topics_with_deadline_and_narrow_triggers(self):
        config=build_publisher({},DEADLINE)
        self.assertEqual(len(config['actions']),34)
        publications=config['actions'][1::2]
        self.assertEqual({x['data']['topic'] for x in publications},set(TOPICS.values())-{TOPICS['cheerlights.color']})
        self.assertTrue(all(x['action']=='mqtt.publish' for x in publications))
        self.assertTrue(all(x['condition']=='template' for x in config['actions'][::2]))
        self.assertEqual((config['mode'],config['max'],config['max_exceeded']),('queued',2,'warning'))
        self.assertEqual(config['triggers'][1]['entity_id'],sorted(HELPERS.values()))
        self.assertIn(DEADLINE,config['conditions'][0]['value_template'])
        for channel in CHANNELS:
            row=render(channel)
            self.assertEqual(row['value'],'unknown')
            self.assertEqual(row['source'],'manual-helper' if channel in HELPERS else 'ha')

    def test_unconfirmed_bindings_and_template_injection_are_rejected(self):
        for binding in [{'entity_id':'light.example'}, {'entity_id':'light.example','confirmed':False},
                        {'entity_id':"light.x') }}",'confirmed':True},
                        {'entity_id':'switch.example','confirmed':True,'unit':'C'}]:
            with self.assertRaises(ValueError): build_publisher({'lights.small':binding},DEADLINE)
        with self.assertRaises(ValueError): build_publisher({'panda.presence':{'entity_id':'binary_sensor.person','confirmed':True}},DEADLINE)
        with self.assertRaises(ValueError): build_publisher({},'never')

    def test_individual_lights_and_helpers_preserve_unknown_unavailable(self):
        for channel in ['lights.tall','lights.small','lights.soldering','lights.ceiling','christmas.mode','scalextric.mode']:
            for value in ['on','off','unknown','unavailable']:
                self.assertEqual(render(channel,value)['value'],value)
        for channel in ['panda.presence','riley.presence']:
            self.assertEqual(render(channel,'on')['value'],'present')
            self.assertEqual(render(channel,'off')['value'],'absent')
        self.assertEqual(render('wardrobe.door','off')['value'],'closed')
        self.assertEqual(render('wardrobe.door','on')['value'],'open')
        self.assertEqual(render('monitors.working','https://bad')['value'],'unknown')

    def test_climate_heat_mode_is_not_active_demand(self):
        self.assertEqual(render('heating.demand','heat',{'hvac_action':'idle'})['value'],'off')
        self.assertEqual(render('heating.demand','heat',{'hvac_action':'heating'})['value'],'on')
        self.assertEqual(render('heating.demand','heat',{})['value'],'unknown')
        self.assertEqual(render('heating.demand','unavailable',{'hvac_action':'heating'})['value'],'unavailable')
        self.assertEqual(render('heating.demand','off',{'hvac_action':'heating'})['value'],'off')

    def test_temperature_requires_real_number_and_known_unit(self):
        self.assertEqual(render('heating.temperature','18.5',{'unit_of_measurement':'°C'})['unit'],'C')
        for value,unit in [('NaN','°C'),('inf','°C'),('18','K')]:
            self.assertEqual(render('heating.temperature',value,{'unit_of_measurement':unit})['value'],'unknown')

    def test_printer_phase_progress_and_unavailable_are_not_idle(self):
        binding={'entity_id':'sensor.example','progress_entity_id':'sensor.example_progress','confirmed':True}
        row=render('printers.a1','RUNNING',binding=binding,extra_states={'sensor.example_progress':'42'})
        self.assertEqual((row['value'],row['progress']),('printing',42))
        for phase in ['unknown','unavailable','prepare','idle','failed']:
            row=render('printers.h2c',phase,binding=binding,extra_states={'sensor.example_progress':'42'})
            self.assertNotIn('progress',row)
        row=render('printers.a1','RUNNING',binding=binding,extra_states={'sensor.example_progress':'101'})
        self.assertNotIn('progress',row)

    def test_sun_and_weather_categories_do_not_leak_position_or_fabricate_snow(self):
        for elevation,expected in [(15,'day'),(0,'dusk'),(-15,'night')]:
            row=render('outside.time','below_horizon',{'elevation':elevation})
            self.assertEqual(row['value'],expected)
            self.assertNotIn('elevation',row)
        self.assertEqual(render('outside.time','below_horizon',{})['value'],'unknown')
        self.assertEqual(render('outside.weather','lightning-rainy')['value'],'storm')
        self.assertEqual(render('outside.weather','snowy')['value'],'unknown')

    def test_numeric_attributes_never_treat_booleans_as_observations(self):
        self.assertEqual(render('outside.time','above_horizon',{'elevation':True})['value'],'unknown')
        binding={'entity_id':'climate.example','confirmed':True,'unit':'C'}
        self.assertEqual(render('heating.temperature','heat',{'current_temperature':True},binding=binding)['value'],'unknown')
        binding={'entity_id':'sensor.example','progress_entity_id':'sensor.example_progress','confirmed':True}
        self.assertNotIn('progress',render('printers.a1','running',binding=binding,extra_states={'sensor.example_progress':True}))

    def test_every_send_rechecks_the_fixed_deadline_even_in_a_queued_run(self):
        config=build_publisher({},DEADLINE)
        instant=datetime.datetime.fromisoformat(DEADLINE.replace('Z','+00:00'))
        env=jinja2.Environment(undefined=jinja2.StrictUndefined)
        def timestamp(value):
            return (value if isinstance(value,datetime.datetime) else datetime.datetime.fromisoformat(value.replace('Z','+00:00'))).timestamp()
        env.globals.update(as_timestamp=timestamp,utcnow=lambda:instant)
        guard=config['conditions'][0]['value_template']
        for action in config['actions'][::2]:
            self.assertEqual(action,{'condition':'template','value_template':guard})
        for delta,expected in [(-.001,'True'),(0,'False'),(.001,'False')]:
            instant=datetime.datetime.fromisoformat(DEADLINE.replace('Z','+00:00'))+datetime.timedelta(seconds=delta)
            self.assertEqual(env.from_string(guard).render(),expected)

    def test_payload_reads_current_source_not_the_queued_trigger_value(self):
        config=build_publisher({'lights.tall':{'entity_id':'light.example','confirmed':True}},DEADLINE)
        payload=config['actions'][1]['data']['payload']
        self.assertIn('states("light.example")',payload)
        self.assertNotIn('trigger.to_state',payload)
        self.assertEqual(render('lights.tall','on')['value'],'on')
        self.assertEqual(render('lights.tall','off')['value'],'off')


if __name__=='__main__': unittest.main()
