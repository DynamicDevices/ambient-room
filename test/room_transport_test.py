# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import datetime
import json
from pathlib import Path
import ssl
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/guest'))
from room_state import RoomState, VALUES, TOPICS, source, record, decode, MAX_AGE
from room_mqtt import RoomSubscriber
from lamp_feed import LatestRoomState, signed_body

NOW=1800000000000


def observation(channel='lights.small',value='on',at=NOW,**extra):
    return {'schema':1,'channel':channel,'value':value,'source':source(channel),
            'observed_at':datetime.datetime.fromtimestamp(at/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),
            'expires_at':at+MAX_AGE,**extra}


def encoded(value): return json.dumps(value,separators=(',',':')).encode()


class StateTests(unittest.TestCase):
    def setUp(self):
        self.clock=NOW
        self.mono=0
        self.state=RoomState(now=lambda:self.clock,monotonic=lambda:self.mono)

    def accept(self,value): return self.state.accept(TOPICS[value['channel']],encoded(value))

    def test_explicit_unknowns_until_subscribed(self):
        self.assertEqual(len(self.state.effective()),18)
        self.assertTrue(all(x['value']=='unknown' for x in self.state.effective().values()))
        self.assertFalse(self.accept(observation()))
        self.state.connection(True)
        self.assertTrue(self.accept(observation()))
        self.assertEqual(self.state.effective()['lights.small']['value'],'on')
        self.assertEqual(self.state.effective()['lights.tall']['value'],'unknown')

    def test_reconnect_resynchronises_without_replay(self):
        self.state.connection(True)
        self.assertTrue(self.accept(observation()))
        self.assertFalse(self.accept(observation(value='off')))
        self.assertFalse(self.accept(observation(at=NOW-1)))
        self.state.connection(False)
        self.assertEqual(self.state.snapshot()['records'],[])
        self.state.connection(True)
        self.assertEqual(self.state.snapshot()['records'],[])
        self.assertFalse(self.accept(observation(at=NOW-1)))
        self.assertTrue(self.accept(observation()))
        self.assertTrue(self.accept(observation(value='off',at=NOW+1)))

    def test_wall_and_monotonic_expiry_clear_old_progress(self):
        self.state.connection(True)
        self.assertTrue(self.accept(observation('printers.a1','printing',progress=55)))
        self.clock-=10000
        self.mono=90
        self.assertEqual(self.state.snapshot()['records'],[])
        self.assertEqual(self.state.effective()['printers.a1']['value'],'unknown')
        self.assertNotIn('progress',self.state.effective()['printers.a1'])
        self.clock=NOW+90000
        self.assertFalse(self.accept(observation()))

    def test_wire_bounds_topic_binding_and_extra_or_duplicate_fields(self):
        self.assertIsNone(decode(TOPICS['lights.tall'],encoded(observation()),NOW))
        self.assertIsNone(decode('other/topic',encoded(observation()),NOW))
        self.assertIsNone(decode(TOPICS['lights.small'],b'x'*1025,NOW))
        raw=encoded(observation()).replace(b'"schema":1',b'"schema":1,"schema":1')
        self.assertIsNone(decode(TOPICS['lights.small'],raw,NOW))
        for value in [observation(entity_id='private'),observation(source='preview'),
                      observation('monitors.working','https://bad'),observation('cheerlights.color','red'),
                      observation('heating.temperature',20),observation('printers.a1','printing',progress=True),
                      observation(expires_at=NOW+90001),observation(at=NOW+5001)]:
            self.assertIsNone(record(value,NOW))

    def test_legacy_tall_is_the_only_legacy_topic_and_never_renews_timestamp(self):
        wire={'schema':1,'state':'off','observed_at':'2027-01-15T08:00:00.123456Z'}
        expected=datetime.datetime.fromisoformat(wire['observed_at'].replace('Z','+00:00')).timestamp()*1000
        row=decode(TOPICS['lights.tall'],encoded(wire),expected)
        self.assertEqual(row['value'],'off')
        self.assertTrue(row['observed_at'].endswith('.123Z'))
        self.assertIsNone(decode(TOPICS['lights.small'],encoded(wire),expected))

    def test_snapshots_cannot_mutate_internal_or_replay_state(self):
        self.state.connection(True)
        self.assertTrue(self.accept(observation()))
        snap=self.state.snapshot();snap['records'][0]['value']='off'
        self.assertEqual(self.state.snapshot()['records'][0]['value'],'on')
        self.assertFalse(self.accept(observation(value='off')))

    def test_python_and_javascript_contracts_have_identical_vocabulary_and_validity(self):
        fixtures=[]
        for channel,values in VALUES.items():
            fixtures.extend(observation(channel,value) for value in values)
        fixtures += [observation('heating.temperature',21.5,unit='C'),
                     observation('cheerlights.color','#12abEF'),
                     observation('printers.h2c','paused',progress=32.5),
                     observation(schema=1.0),observation(schema=True),
                     observation('heating.temperature',True,unit='C'),
                     observation('heating.temperature',20,unit='K'),
                     observation('printers.a1','printing',progress=101),observation(source='preview'),
                     observation('cheerlights.color','javascript:bad'),observation(extra='forbidden')]
        code="""import {roomRecord,LIVE_ROOM_CHANNELS,roomTopic} from './public/room-contract.js';
          let text='';for await(const chunk of process.stdin)text+=chunk;
          const x=JSON.parse(text);console.log(JSON.stringify({channels:Object.fromEntries(Object.keys(LIVE_ROOM_CHANNELS).map(k=>[k,roomTopic(k)])),valid:x.fixtures.map(v=>!!roomRecord(v,x.now))}));"""
        result=subprocess.run(['node','--input-type=module','-e',code],input=json.dumps({'fixtures':fixtures,'now':NOW}),
                              text=True,capture_output=True,check=True,cwd=ROOT,timeout=10)
        js=json.loads(result.stdout)
        self.assertEqual(js['channels'],TOPICS)
        self.assertEqual(js['valid'],[record(value,NOW) is not None for value in fixtures])


class SubscriberTests(unittest.TestCase):
    def setUp(self):
        self.client=Mock();self.client.subscribe.return_value=(0,42)
        self.state=RoomState(now=lambda:NOW)
        self.sub=RoomSubscriber(host='ambient-room-mqtt.internal',username='ambient_tall_lamp',
                                password='x'*32,client=self.client,state=self.state)

    def test_tls_and_only_eighteen_exact_topics_with_no_publish(self):
        context=self.client.tls_set_context.call_args.args[0]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
        self.client.on_connect(self.client,None,{},0)
        self.client.subscribe.assert_called_once_with([(topic,1) for topic in TOPICS.values()])
        self.assertTrue(all('+' not in topic and '#' not in topic for topic in self.sub.topics))
        self.client.publish.assert_not_called();self.client.tls_insecure_set.assert_not_called()

    def test_all_suback_grants_required_before_messages_are_accepted(self):
        self.client.on_connect(self.client,None,{},0)
        msg=SimpleNamespace(topic=TOPICS['lights.small'],payload=encoded(observation()))
        for mid,grants in [(42,[1]*17),(43,[1]*18),(42,[1]*17+[128])]:
            self.client.on_subscribe(self.client,None,mid,grants)
            self.client.on_message(self.client,None,msg)
            self.assertEqual(self.sub.snapshot()['records'],[])
        self.client.on_subscribe(self.client,None,42,[1]*18)
        self.client.on_message(self.client,None,msg)
        self.assertEqual(self.sub.snapshot()['records'][0]['value'],'on')
        self.client.on_disconnect(self.client,None,0)
        self.assertEqual(self.sub.snapshot()['records'],[])


class RelayTests(unittest.TestCase):
    def test_latest_pending_coalesces_all_channels_but_disconnect_invalidates_it(self):
        state=LatestRoomState(now=lambda:NOW)
        state.connection(True)
        for value in [observation(),observation('printers.a1','printing',progress=10)]:
            self.assertTrue(state.accept(TOPICS[value['channel']],encoded(value)))
        self.assertEqual(state.pending.qsize(),1)
        pending=state.pending.get_nowait()
        self.assertEqual(len(pending['records']),2)
        state.connection(False)
        self.assertEqual(state.pending.qsize(),0)
        self.assertEqual(state.snapshot()['records'],[])
        self.assertEqual(len(pending['records']),2,'previous local body must not be used after disconnect')

    def test_room_body_has_explicit_media_type_and_original_timestamps(self):
        value={'schema':1,'records':[observation()]}
        body,headers=signed_body(value,'a'*64,1000,room=True)
        self.assertEqual(json.loads(body),value)
        self.assertEqual(headers['Content-Type'],'application/vnd.ambient-room.v1+json')
        self.assertEqual(headers['X-Ambient-Time'],'1000000')


if __name__=='__main__': unittest.main()
