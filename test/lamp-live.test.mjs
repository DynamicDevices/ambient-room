// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {lampObservation,publish,TallLamp} from '../cloudflare/lamp-live.mjs';
import {liveValue} from '../public/room-live.js';
const now=Date.now(),observation=(state='on',at=now)=>({schema:1,state,observed_at:new Date(at).toISOString()});
const body=JSON.stringify(observation());
test('bounded exact canonical observations, freshness and supported states',()=>{
  for(const state of ['on','off','unknown','unavailable'])assert.ok(lampObservation(JSON.stringify(observation(state)),now));
  for(const value of [body+' ',body.replace('"schema":1','"schema":1,"schema":1'),JSON.stringify(observation('open')),JSON.stringify(observation('on',now-91000)),JSON.stringify(observation('on',now+6000)),'x'.repeat(1025)])assert.equal(lampObservation(value,now),null);
});
test('publish rejects reads, routes, signatures, timestamp replay, large bodies; authenticated writes use fixed DO',async()=>{
  const key='a'.repeat(64);let reads=0;
  const env={LAMP_PUBLISH_KEY:key,TALL_LAMP:{idFromName:name=>{assert.equal(name,'tall-lamp');return name;},get:()=>({fetch:async()=>{reads++;return new Response(null,{status:204});}})}};
  const stamp=String(Date.now()),signature=createHmac('sha256',key).update(stamp+'\n'+body).digest('hex');
  const req=(method='POST',text=body,headers={},path='/state')=>new Request('https://ambient-feed.dynamicdevices.co.uk'+path,{method,headers:{'X-Ambient-Time':stamp,'X-Ambient-Signature':signature,...headers},...(method==='POST'?{body:text}:{})});
  assert.equal((await publish(req('GET'),env)).status,405);
  assert.equal((await publish(req('POST',body,{},'/other'),env)).status,404);
  assert.equal((await publish(req('POST',body,{'X-Ambient-Signature':'0'.repeat(64)}),env)).status,401);
  assert.equal((await publish(req('POST',body,{'X-Ambient-Time':String(now-31000)}),env)).status,401);
  assert.equal((await publish(req('POST','a'.repeat(1025)),env)).status,413);
  assert.equal(reads,0);assert.equal((await publish(req(),env)).status,204);assert.equal(reads,1);
});
function context(){
  const data=new Map(),sockets=[];let ready;
  return {storage:{get:async k=>data.get(k),put:async(k,v)=>data.set(k,v),setAlarm:async()=>{}},
    blockConcurrencyWhile:f=>{ready=f();},ready:()=>ready,getWebSockets:()=>sockets,sockets};
}
test('object orders observations, idempotent retry, conflicting replay denied, stale goes unknown',async()=>{
  const ctx=context(),object=new TallLamp(ctx);await ctx.ready();
  const send=value=>object.fetch(new Request('https://lamp/publish',{method:'POST',body:JSON.stringify(value)}));
  assert.equal((await send(observation())).status,204);
  assert.equal((await send(observation())).status,204);
  assert.equal((await send(observation('off'))).status,409);
  assert.equal((await send(observation('off',now-100))).status,409);
  assert.equal(object.snapshot().state,'on');object.latest=observation('on',now-91000);assert.equal(object.snapshot().state,'unknown');
});
test('established sockets expire, messages cannot control, no identity in state',async()=>{
  const ctx=context(),object=new TallLamp(ctx);await ctx.ready();let closed,sent;
  const socket={deserializeAttachment:()=>({expires:Date.now()-1}),close:(code)=>{closed=code;},send:value=>{sent=value;}};
  object.sockets.add(socket);object.timers.set(socket,{expires:Date.now()-1});await object.alarm();assert.equal(closed,4001);assert.equal(sent,undefined);
  closed=null;object.webSocketMessage(socket,'on');assert.equal(closed,4003);
  assert.deepEqual(Object.keys(object.snapshot()),['schema','state','observed_at','expires_at']);
});
test('browser expires source state independently and rejects malformed data',()=>{
  assert.equal(liveValue({schema:1,state:'on',observed_at:new Date(now-91000).toISOString(),expires_at:now-1000},now).state,'unknown');
  assert.equal(liveValue({schema:1,state:'on',observed_at:'bad',expires_at:now+100},now),null);
  assert.equal(liveValue({schema:1,state:'execute',observed_at:null,expires_at:0},now),null);
});
