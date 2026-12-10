// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {makeCheerLightsPublisher} from '../scripts/cheerlights-publisher.mjs';
import {roomRecord} from '../public/room-contract.js';

const start=Date.parse('2026-12-10T12:00:00.000Z');
const stopAt=new Date(start+300000).toISOString();
const fresh=(at=start)=>({schema:1,status:'fresh',color:'#800080',observedAt:new Date(at).toISOString()});

test('one exact retained colour record preserves source observation time',async()=>{
  let clock=start;const sent=[];
  const send=makeCheerLightsPublisher({stopAt,now:()=>clock,feed:async()=>fresh(),publish:async(...args)=>sent.push(args)});
  assert.deepEqual(await send(),{published:true});
  clock+=20000;assert.equal((await send()).reason,'already-accepted');
  assert.equal(sent.length,1);
  const [topic,payload,options]=sent[0],record=JSON.parse(payload);
  assert.equal(topic,'dd/ambient-room/v1/cheerlights/color/state');
  assert.deepEqual(options,{qos:1,retain:true});
  assert.deepEqual(roomRecord(record,clock),record);
  assert.equal(record.observed_at,new Date(start).toISOString());
  assert.equal(record.expires_at,start+90000);
});

test('unknown, stale, invalid and expired feed values cannot become fresh publications',async()=>{
  for(const observation of [null,{...fresh(),status:'unknown'},{...fresh(),status:'stale'},
    {...fresh(),color:'red'},{...fresh(),observedAt:'bad'},fresh(start-90000),fresh(start+6000)]){
    const send=makeCheerLightsPublisher({stopAt,now:()=>start,feed:async()=>observation,
      publish:async()=>assert.fail('Must not publish')});
    assert.equal((await send()).published,false);
  }
});

test('fixed cutoff is checked before fetching and after delayed feed completion',async()=>{
  let clock=start+300000,calls=0;
  const send=makeCheerLightsPublisher({stopAt,now:()=>clock,feed:async()=>{calls++;clock=start+300000;return fresh();},
    publish:async()=>assert.fail('Must not publish')});
  assert.equal((await send()).reason,'deadline');assert.equal(calls,0);
  clock=start;assert.equal((await send()).reason,'deadline');assert.equal(calls,1);
});

test('concurrent demand coalesces; failed broker acceptance stays retryable',async()=>{
  let finish,calls=0,fail=true;
  const feed=new Promise(resolve=>{finish=resolve;});
  const send=makeCheerLightsPublisher({stopAt,now:()=>start,feed:()=>feed,publish:async()=>{
    calls++;if(fail)throw new Error('Broker rejected');
  }});
  const a=send(),b=send();assert.equal(a,b);finish(fresh());
  await assert.rejects(a,/Broker rejected/);
  fail=false;assert.equal((await send()).published,true);assert.equal(calls,2);
  assert.equal((await send()).reason,'already-accepted');assert.equal(calls,2);
});

test('same colour newly observed can refresh but malformed configuration fails closed',async()=>{
  let clock=start,count=0;
  const send=makeCheerLightsPublisher({stopAt,now:()=>clock,feed:async()=>fresh(clock),publish:async()=>{count++;}});
  await send();clock+=20001;await send();assert.equal(count,2);
  for(const options of [{},{publish:()=>{},stopAt:'tomorrow'},{publish:()=>{},stopAt:'2026-12-10T12:05:00Z'}])
    assert.throws(()=>makeCheerLightsPublisher(options));
});

test('older or conflicting equal-time observations cannot replace accepted colour',async()=>{
  let observation=fresh(),count=0;
  const send=makeCheerLightsPublisher({stopAt,now:()=>start,feed:async()=>observation,publish:async()=>{count++;}});
  await send();
  observation=fresh(start-1);assert.equal((await send()).reason,'out-of-order');
  observation={...fresh(),color:'#ffffff'};assert.equal((await send()).reason,'out-of-order');
  assert.equal(count,1);
});

test('an observation expiring immediately before send is rejected',async()=>{
  const times=[start,start,start+90000];
  const send=makeCheerLightsPublisher({stopAt,now:()=>times.shift(),feed:async()=>fresh(),
    publish:async()=>assert.fail('Must not publish')});
  assert.equal((await send()).reason,'invalid-or-expired');
});
