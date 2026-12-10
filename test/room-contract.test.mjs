// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {LIVE_ROOM_CHANNELS,ROOM_MAX_AGE,roomSource,roomTopic,roomRecord,roomSnapshot,effectiveRoomRecord,acceptRoomRecord} from '../public/room-contract.js';
const now=Date.parse('2026-12-10T08:00:00.000Z');
const record=(channel='lights.tall',value='on',extra={})=>({schema:1,channel,value,source:roomSource(channel),observed_at:new Date(now).toISOString(),expires_at:now+ROOM_MAX_AGE,...extra});

test('all eighteen components have exact topics and explicit freshness states',()=>{
  assert.equal(Object.keys(LIVE_ROOM_CHANNELS).length,18);
  const topics=[];
  for(const [channel,values] of Object.entries(LIVE_ROOM_CHANNELS)){
    const topic=roomTopic(channel);topics.push(topic);
    assert.match(topic,/^dd\/ambient-room\/v1\/[a-z]+\/[a-z0-9]+\/state$/);
    for(const value of values){
      const wire=record(channel,value);
      assert.deepEqual(roomRecord(wire,now),wire);
      assert.equal(effectiveRoomRecord(wire,now).value,value);
      assert.equal(effectiveRoomRecord(wire,now+ROOM_MAX_AGE).value,'unknown');
    }
  }
  assert.equal(new Set(topics).size,18);
  assert.throws(()=>roomTopic('__proto__'));
  assert.throws(()=>roomTopic('lights.unknown'));
});

test('bounded data-only printer, temperature and colour records',()=>{
  assert.ok(roomRecord(record('printers.a1','printing',{progress:42}),now));
  assert.ok(roomRecord(record('heating.temperature',16.2,{unit:'C'}),now));
  assert.ok(roomRecord(record('cheerlights.color','#12abEF'),now));
  for(const wire of [record('heating.temperature',16.2),record('heating.temperature',Infinity,{unit:'C'}),
    record('lights.tall','on',{unit:'C'}),record('lights.tall','on',{progress:42}),
    record('printers.h2c','printing',{progress:-1}),record('printers.h2c','printing',{progress:101}),
    record('cheerlights.color','https://example.com/'),record('cheerlights.color','<script>'),
    record('lights.tall','on',{entity_id:'private-device'}),record('lights.tall','on',{value:'x'.repeat(1025)}),
    record('panda.presence','present',{source:'ha'})])assert.equal(roomRecord(wire,now),null);
  const wire=record('printers.a1','printing',{progress:42});
  assert.equal(effectiveRoomRecord(wire,now+ROOM_MAX_AGE).progress,undefined);
  assert.equal(wire.progress,42);
});

test('timestamps, replay, duplicates, unknown fields and unsafe objects fail closed',()=>{
  const first=record();
  assert.deepEqual(acceptRoomRecord(first,{...first},now),first);
  assert.equal(acceptRoomRecord(first,record('lights.tall','off'),now),null);
  const older=record('lights.tall','off',{observed_at:new Date(now-1).toISOString(),expires_at:now-1+ROOM_MAX_AGE});
  assert.equal(acceptRoomRecord(first,older,now),null);
  assert.equal(roomRecord({...first,expires_at:first.expires_at+1},now),null);
  assert.equal(roomRecord({...first,observed_at:'yesterday'},now),null);
  assert.equal(roomRecord(first,now-5001),null);
  for(const value of [null,[],JSON.parse('{"__proto__":{"polluted":true}}'),{...first,constructor:'x'}])assert.equal(roomRecord(value,now),null);
  assert.equal({}.polluted,undefined);
  assert.deepEqual(roomSnapshot({schema:1,records:[first]},now),{schema:1,records:[first]});
  assert.equal(roomSnapshot({schema:1,records:[first,first]},now),null);
  assert.equal(roomSnapshot({schema:1,records:[first],home:'private'},now),null);
});
