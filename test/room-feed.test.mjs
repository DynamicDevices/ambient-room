// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {TallLamp,publish,roomObservation,ROOM_CONTENT_TYPE} from '../cloudflare/lamp-live.mjs';
import {followRoom} from '../public/room-live.js';
import {roomSource,ROOM_MAX_AGE,effectiveRoomRecord} from '../public/room-contract.js';
const at=Date.now();
const record=(channel='lights.small',value='on',time=at,extra={})=>({schema:1,channel,value,source:roomSource(channel),
  observed_at:new Date(time).toISOString(),expires_at:time+ROOM_MAX_AGE,...extra});
const batch=(...records)=>({schema:1,records});
function context(){
  const data=new Map();let ready;
  return {data,storage:{get:async k=>data.get(k),put:async(k,v)=>{
    for(const [name,value] of typeof k==='string'?[[k,v]]:Object.entries(k))data.set(name,structuredClone(value));
  },setAlarm:async()=>{}},blockConcurrencyWhile:f=>{ready=f();},ready:()=>ready};
}
test('whole-room ingestion rejects empty, stale, oversized and private or executable fields',()=>{
  assert.ok(roomObservation(JSON.stringify(batch(record())),at));
  for(const payload of [batch(),batch(record('lights.small','on',at-ROOM_MAX_AGE)),
    batch(record('lights.small','on',at,{entity_id:'private'})),batch(record('monitors.working','https://bad')),
    batch(record(),record()),{...batch(record()),command:'turn_on'}])
    assert.equal(roomObservation(JSON.stringify(payload),at),null);
  assert.equal(roomObservation('x'.repeat(16385),at),null);
});
test('same machine authentication, fixed storage identity, separate bounded room payload',async()=>{
  const key='c'.repeat(64);let routed;
  const env={LAMP_PUBLISH_KEY:key,TALL_LAMP:{idFromName:name=>{assert.equal(name,'tall-lamp');return name;},
    get:()=>({fetch:async(url,init)=>{routed={url,init};return new Response(null,{status:204});}})}};
  const request=(text,valid=true,type=ROOM_CONTENT_TYPE)=>{
    const stamp=String(Date.now());return new Request('https://ambient-feed.dynamicdevices.co.uk/state',{
      method:'POST',body:text,headers:{'Content-Type':type,'X-Ambient-Time':stamp,
        'X-Ambient-Signature':valid?createHmac('sha256',key).update(stamp+'\n'+text).digest('hex'):'0'.repeat(64)}});
  };
  const text=JSON.stringify(batch(record()));
  assert.equal((await publish(request(text,false),env)).status,401);assert.equal(routed,undefined);
  assert.equal((await publish(request(text),env)).status,204);assert.equal(routed.url,'https://lamp/room-publish');
  assert.deepEqual(JSON.parse(routed.init.body),JSON.parse(text));
  assert.equal((await publish(request('x'.repeat(16385)),env)).status,413);
  assert.equal((await publish(request(text,true,'application/json'),env)).status,400);
});
test('atomic batch replay checks, independent channels and durable latest-only restore',async()=>{
  const ctx=context(),object=new TallLamp(ctx);await ctx.ready();
  const send=(...records)=>object.fetch(new Request('https://lamp/room-publish',{method:'POST',body:JSON.stringify(batch(...records))}));
  assert.equal((await send(record(),record('printers.a1','printing',at,{progress:45}))).status,204);
  assert.equal((await send(record())).status,204);
  assert.equal((await send(record('lights.small','off'),record('panda.presence','present'))).status,409);
  assert.equal(object.roomLatest.has('panda.presence'),false);
  assert.equal((await send(record('lights.small','off',at-1))).status,409);
  assert.equal((await send(record('lights.small','off',at+1))).status,204);
  assert.equal(ctx.data.size,1);assert.equal(ctx.data.get('room-latest').records.length,2);
  const recovered=new TallLamp(ctx);await ctx.ready();
  assert.deepEqual(recovered.snapshot(true),object.snapshot(true));
  const stale=effectiveRoomRecord(recovered.roomLatest.get('printers.a1'),at+90000);
  assert.equal(stale.value,'unknown');assert.equal(stale.progress,undefined);
});
test('legacy lamp and room views converge without cross-path replay',async()=>{
  const ctx=context(),object=new TallLamp(ctx);await ctx.ready();
  const send=(path,body)=>object.fetch(new Request('https://lamp/'+path,{method:'POST',body:JSON.stringify(body)}));
  assert.equal((await send('publish',{schema:1,state:'on',observed_at:new Date(at).toISOString()})).status,204);
  assert.equal(object.snapshot(true).records[0].value,'on');
  assert.equal((await send('room-publish',batch(record('lights.tall','off',at+1)))).status,204);
  assert.equal(object.snapshot().state,'off');
  assert.equal((await send('publish',{schema:1,state:'on',observed_at:new Date(at).toISOString()})).status,409);
  const object2=new TallLamp(ctx);await ctx.ready();assert.equal(object2.snapshot().state,'off');
  assert.equal(object2.snapshot(true).records[0].value,'off');
});
function transport(){
  let clock=at;const jobs=new Map(),sockets=[],values=[];let sequence=0;
  class Socket{
    constructor(url){this.url=url;sockets.push(this);}
    message(value){this.onmessage({data:JSON.stringify(value)});}
    close(){this.closed=true;this.onclose?.();}
  }
  const stop=followRoom(value=>values.push(value),{Socket,location:{host:'ambient.dynamicdevices.co.uk'},now:()=>clock,
    timers:{set:(fn,delay)=>{jobs.set(++sequence,{fn,delay});return sequence;},clear:id=>jobs.delete(id)}});
  return {sockets,values,jobs,stop,setClock:value=>{clock=value;}};
}
test('browser initial/missing/expired/disconnected states stay unknown; no fake progress',()=>{
  const t=transport();try{
    assert.equal(t.sockets[0].url,'wss://ambient.dynamicdevices.co.uk/api/live/room');
    assert.equal(Object.keys(t.values[0].channels).length,18);
    assert.ok(Object.values(t.values[0].channels).every(x=>x.value==='unknown'&&!x.fresh));
    t.sockets[0].message(batch(record(),record('printers.a1','printing',at,{progress:45})));
    assert.equal(t.values.at(-1).channels['lights.small'].value,'on');
    assert.equal(t.values.at(-1).channels['lights.tall'].value,'unknown');
    t.setClock(at+90000);[...t.jobs.values()][0].fn();
    assert.equal(t.values.at(-1).channels['printers.a1'].value,'unknown');
    assert.equal(t.values.at(-1).channels['printers.a1'].progress,undefined);
    t.sockets[0].close();assert.equal(t.values.at(-1).connected,false);
    assert.ok(Object.values(t.values.at(-1).channels).every(x=>x.value==='unknown'));
  }finally{t.stop();assert.equal(t.jobs.size,0);}
});
test('browser rejects conflicting snapshots and rollback after reconnect; disposal stops callbacks',()=>{
  const t=transport();
  t.sockets[0].message(batch(record()));t.sockets[0].close();
  [...t.jobs.values()][0].fn();assert.equal(t.sockets.length,2);
  t.sockets[1].message(batch(record('lights.small','off',at-1)));assert.equal(t.sockets[1].closed,true);
  assert.equal(t.values.at(-1).connected,false);
  const size=t.values.length;t.stop();t.sockets[1].message(batch(record()));assert.equal(t.values.length,size);
});
