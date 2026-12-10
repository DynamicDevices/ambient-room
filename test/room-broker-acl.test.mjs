// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {roomBrokerAcl} from '../scripts/room-broker-acl.mjs';
import {LIVE_ROOM_CHANNELS,roomTopic} from '../public/room-contract.js';

test('broker policy has exactly eighteen writes and eighteen reads, no combined rights',()=>{
  const lines=roomBrokerAcl({publisher:'test_writer',subscriber:'test_reader'}).trim().split('\n');
  assert.equal(lines.length,38);
  assert.equal(lines[0],'user test_writer');assert.equal(lines[19],'user test_reader');
  const topics=Object.keys(LIVE_ROOM_CHANNELS).map(roomTopic);
  assert.equal(topics.length,18);
  assert.deepEqual(lines.slice(1,19),topics.map(topic=>'topic write '+topic));
  assert.deepEqual(lines.slice(20),topics.map(topic=>'topic read '+topic));
  assert.ok(lines.every(line=>!line.includes('readwrite')&&!line.includes('#')&&!line.includes('+')&&!line.startsWith('pattern ')));
});

test('policy usernames cannot inject ACL sections, anonymous rights or wildcard topics',()=>{
  for(const publisher of [undefined,null,'','writer\nuser intruder','writer reader','reader#','reader+','reader/other','writer\r','é'])
    assert.throws(()=>roomBrokerAcl({publisher,subscriber:'reader'}));
  assert.throws(()=>roomBrokerAcl({publisher:'same',subscriber:'same'}));
  assert.throws(()=>roomBrokerAcl({publisher:'writer',subscriber:'reader\ntopic read #'}));
});

test('literal separate policy generation is deterministic and grants nothing by itself',()=>{
  const roles={publisher:'project_writer-1',subscriber:'project_reader-1'};
  assert.equal(roomBrokerAcl(roles),roomBrokerAcl({...roles}));
  assert.deepEqual(roles,{publisher:'project_writer-1',subscriber:'project_reader-1'});
});
