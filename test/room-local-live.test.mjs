// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {followLocalRoom} from '../public/room-local-live.js';
import {createLocalRoomFeed,admitLocalRoomEvents,localRoomRecord} from '../scripts/local-room-events.mjs';
const location={protocol:'http:',hostname:'127.0.0.1',port:'8787'};
const record=(channel='lights.ceiling',at=1000,value='on')=>({schema:1,channel,value,source:'ha',observed_at:new Date(at).toISOString(),expires_at:at+90000});
function client(){let source,at=1000;const outputs=[],pending=new Map();let sequence=0;
  class Source{constructor(url){assert.equal(url,'http://127.0.0.1:8787/api/live/room/events');source=this;this.closed=false;this.events=new Map();}
    addEventListener(name,fn){this.events.set(name,fn);}removeEventListener(name){this.events.delete(name);}close(){this.closed=true;}}
  const stop=followLocalRoom(value=>outputs.push(value),{Source,location,now:()=>at,timers:{set:(fn)=>{const id=++sequence;pending.set(id,fn);return id;},clear:id=>pending.delete(id)}});
  return {source,outputs,stop,pending,message:records=>source.onmessage({data:JSON.stringify({schema:1,records})}),advance:value=>{at=value;for(const fn of [...pending.values()])fn();}};
}
test('local feed is explicit, exact-loopback only; no production WSS fallback',()=>{
  for(const changed of [{protocol:'https:'},{hostname:'localhost'},{hostname:'example.com'},{port:'443'}])
    assert.throws(()=>followLocalRoom(()=>{},{Source:class{},location:{...location,...changed}}),/Exact loopback/);
});
test('existing legacy tall publisher converts only its exact wire schema and source time',()=>{
  const raw={schema:1,state:'on',observed_at:'1970-01-01T00:00:01.000123Z'};
  assert.deepEqual(localRoomRecord('lights.tall',raw,1000),record('lights.tall',1000));
  assert.deepEqual(localRoomRecord('lights.tall',{...raw,observed_at:'1970-01-01T00:00:01.000123+00:00'},1000),record('lights.tall',1000));
  assert.equal(localRoomRecord('lights.small',raw,1000),null);
  assert.equal(localRoomRecord('lights.tall',{...raw,extra:'no'},1000),null);
  assert.equal(localRoomRecord('lights.small',record('lights.ceiling'),1000),null);
  assert.equal(localRoomRecord('lights.tall',{...raw,state:'surprise'},1000),null);
});
test('actual records preserve source times, expire to unknown and disconnect without turning devices off',()=>{
  const h=client();assert.equal(h.outputs.at(-1).connected,false);h.message([record()]);
  assert.equal(h.outputs.at(-1).channels['lights.ceiling'].value,'on');
  assert.equal(h.outputs.at(-1).channels['lights.soldering'].value,'unknown');
  h.advance(91000);assert.equal(h.outputs.at(-1).channels['lights.ceiling'].value,'unknown');
  h.source.onerror();assert.equal(h.outputs.at(-1).connected,false);h.stop();assert.equal(h.source.closed,true);assert.equal(h.pending.size,0);
});
test('malformed, extra fields, oversized, changed source and timestamp regression fail closed',()=>{
  for(const bad of [{...record(),secret:'hidden'},{...record(),source:'manual-helper'},record('lights.ceiling',999),{...record(),value:'x'.repeat(17000)}]){
    const h=client();h.message([record()]);h.message([bad]);assert.equal(h.source.closed,true);assert.equal(h.outputs.at(-1).connected,false);h.stop();
  }
});
test('malformed message permanently cancels callbacks including an already queued delivery',()=>{
  const h=client(),queued=h.source.onmessage;h.message([record()]);
  h.message([{...record(),secret:'forbidden'}]);const count=h.outputs.length;
  queued({data:JSON.stringify({schema:1,records:[record('lights.ceiling',1001)]})});
  assert.equal(h.outputs.length,count);assert.equal(h.source.onmessage,null);
  assert.equal(h.source.events.size,0);assert.equal(h.pending.size,0);
});
const req=extra=>({method:'GET',url:'/api/live/room/events',headers:{host:'127.0.0.1:8787'},...extra});
function response(backpressure=false){const value=new EventEmitter();return Object.assign(value,{chunks:[],writeHead(code,headers){this.code=code;this.headers=headers;},write(chunk){this.chunks.push(chunk);return !backpressure;},end(){this.ended=true;this.emit('close');},destroy(){this.destroyed=true;this.emit('close');}});}
test('local route rejects cross-site/foreign host/method/path and keeps only two bounded clients',()=>{
  for(const changed of [{method:'POST'},{url:'/api/live/room/events?secret=x'},{headers:{host:'example.com'}},{headers:{host:'127.0.0.1:8787',origin:'https://evil.example'}},{headers:{host:'127.0.0.1:8787','sec-fetch-site':'cross-site'}}])assert.equal(admitLocalRoomEvents(req(changed)),false);
  const feed=createLocalRoomFeed({now:()=>1000,deadline:999999});feed.update(record());
  const a=response(),b=response(),c=response();feed.connect(req(),a);feed.connect(req(),b);feed.connect(req(),c);
  assert.equal(a.code,200);assert.equal(a.headers['Cache-Control'],'no-store');assert.equal(c.code,429);
  feed.close();assert.equal(a.ended,true);assert.equal(b.ended,true);
});
test('server refuses invalid/deferred printer records, backlog and expired admission',()=>{
  let now=1000;const feed=createLocalRoomFeed({now:()=>now,deadline:2000});feed.update(record());
  const slow=response(true);feed.connect(req(),slow);assert.equal(slow.destroyed,true);assert.equal(feed.summary.clients,0);
  assert.throws(()=>feed.update(record('printers.a1',1000,'idle')),/Invalid/);
  now=2000;const denied=response();feed.connect(req(),denied);assert.equal(denied.code,503);
  assert.throws(()=>feed.update(record()),/ended/);feed.close();
});
