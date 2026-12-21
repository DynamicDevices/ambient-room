// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {observedEncoder} from '../scripts/browser-observed-encoder.mjs';
import {LIVE_ROOM_CHANNELS,roomSource} from '../public/room-contract.js';
import {withOfflineRoomCapture} from '../scripts/offline-room-capture.mjs';
import {playerSnapshot} from '../public/room-player-display.js';
const source='a'.repeat(64);
function fixture(){const at=Date.now()-100;return Buffer.from(JSON.stringify({schema:1,records:Object.keys(LIVE_ROOM_CHANNELS).map(channel=>({schema:1,channel,value:'unknown',source:roomSource(channel),observed_at:new Date(at).toISOString(),expires_at:at+90000}))}));}
function mock({draw=()=>{},afterOutput=()=>{},supports=true,normalise=config=>config,outputDelay=0,outputError=false,dropOutput=false,fastTimeout=false,initiallyLost=false}={}){
 let closed=0,framesClosed=0,flushes=0,instance,lost=initiallyLost;const listeners=new Map();
 const canvas={getContext:()=>({isContextLost:()=>lost}),addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:(name,fn)=>{if(listeners.get(name)===fn)listeners.delete(name);}};
 class Encoder {
  static async isConfigSupported(config){return {supported:supports,config:normalise(config)};}
  constructor(options){this.options=options;this.state='unconfigured';this.encodeQueueSize=0;instance=this;}
  configure(){this.state='configured';}
  encode(frame,{keyFrame}){const emit=()=>{if(outputError){this.options.error(Error('native encode failed'));return;}if(dropOutput)return;const data=new Uint8Array([0,0,0,1,0x65]);this.options.output({byteLength:data.length,timestamp:frame.timestamp,type:keyFrame?'key':'delta',copyTo:out=>out.set(data)});afterOutput();};if(outputDelay)setTimeout(emit,outputDelay);else emit();}
  async flush(){flushes++;}
  close(){this.state='closed';closed++;}
 }
 class Frame {constructor(_,options){Object.assign(this,options);}close(){framesClosed++;}}
 const timer=(fn,ms)=>setTimeout(fn,fastTimeout&&ms===2000?5:ms);
 const context=vm.createContext({window:{},VideoEncoder:Encoder,VideoFrame:Frame,Uint8Array,Error,performance,setTimeout:timer,clearTimeout,document:{querySelector:()=>canvas},__ambientRoomCapture:{benchmarkFrame:(...args)=>draw(...args)??{calls:1,triangles:1,points:0,gpu_completion_barrier:true}},btoa:s=>Buffer.from(s,'binary').toString('base64')});
 return {evaluate:async expression=>JSON.parse(JSON.stringify(await vm.runInContext(expression,context))),counts:()=>({closed,framesClosed}),flushes:()=>flushes,
  lateError:()=>instance.options.error(Error('late native failure')),
  trailingChunk:()=>instance.options.output({byteLength:1,timestamp:50000,type:'delta',copyTo:out=>out.fill(1)}),
  pendingQueue:()=>{instance.encodeQueueSize=1;},
  loseContext:(event=true)=>{lost=true;if(event)listeners.get('webglcontextlost')?.();},
  listeners:()=>listeners.size,
  loseEncoder:()=>{instance.state='unconfigured';}};
}
const clockNow=()=>({earliest:Date.now()-1,latest:Date.now()+1});

test('long mode requires and arms an independent602s cutoff, then clears it on finish',async t=>{
 t.mock.timers.enable({apis:['setTimeout']});
 await assert.rejects(observedEncoder({...mock(),sceneSha256:source,clockNow,signal:new AbortController().signal,mode:'ten-minute-qualification'}),/Independent active/);
 for(const finish of [false,true]){
  let stopped=0;const encoder=await observedEncoder({...mock(),sceneSha256:source,clockNow,signal:new AbortController().signal,mode:'ten-minute-qualification',onActiveDeadline:()=>stopped++});
  await encoder.frame(fixture());
  if(finish)await encoder.finish(1);
  t.mock.timers.tick(601999);assert.equal(stopped,0);
  t.mock.timers.tick(1);assert.equal(stopped,finish?0:1);
  if(!finish)await assert.rejects(encoder.finish(1),/failed/);
 }
});

test('abort and abandonment clear the active cutoff and context listener',async t=>{
 t.mock.timers.enable({apis:['setTimeout']});
 for(const aborted of [false,true]){
  const controller=new AbortController(),browser=mock();let stopped=0;
  const encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:controller.signal,mode:'ten-minute-qualification',onActiveDeadline:()=>stopped++});
  await encoder.frame(fixture());
  if(aborted)controller.abort();else await encoder.close();
  t.mock.timers.tick(602000);assert.equal(stopped,0);assert.equal(browser.listeners(),0);
 }
});

test('browser enforces cumulative and queued byte caps before allocating output',async()=>{
 for(const [field,value]of [['bytes',450000000],['queuedBytes',16777216]]){
  const browser=mock(),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:new AbortController().signal,mode:'ten-minute-qualification',onActiveDeadline:()=>{}});
  await browser.evaluate(`window.__ambientObservedEncoder.${field}=${value}`);
  await assert.rejects(encoder.frame(fixture()),/overflow/);
  assert.equal(browser.counts().closed,1);assert.equal(browser.listeners(),0);
 }
});

test('lost contexts and missing/zero/fractional draws cannot be encoded',async()=>{
 await assert.rejects(observedEncoder({...mock({initiallyLost:true}),sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)}),/Live room WebGL/);
 for(const drawn of [{calls:0},{triangles:0},{calls:.5},{triangles:.5},{gpu_completion_barrier:false}]){
  const browser=mock({draw:()=>({calls:1,triangles:1,points:0,gpu_completion_barrier:true,...drawn})});
  const encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
  await assert.rejects(encoder.frame(fixture()),/integer|GPU measurement/);
  assert.equal(browser.counts().framesClosed,0);assert.equal(browser.counts().closed,1);assert.equal(browser.listeners(),0);
 }
 for(const event of [true,false]){
  let browser;browser=mock({draw:()=>{browser.loseContext(event);}});
  const encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
  await assert.rejects(encoder.frame(fixture()),/context lost/);assert.equal(browser.counts().framesClosed,0);assert.equal(browser.listeners(),0);
  let after;after=mock({afterOutput:()=>after.loseContext(event)});
  const pending=await observedEncoder({...after,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
  await assert.rejects(pending.frame(fixture()),/context lost/);assert.equal(after.listeners(),0);
 }
 const browser=mock(),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 await encoder.frame(fixture());browser.loseContext();await assert.rejects(encoder.finish(1),/context lost/);assert.equal(browser.listeners(),0);
});

test('one clock proof per input validation is shared by every row',async()=>{
 let calls=0;const browser=mock(),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow:()=>{calls++;return clockNow();},signal:AbortSignal.timeout(2000)});
 const bytes=fixture();await encoder.frames([bytes,bytes,bytes,bytes]);
 // Each input is checked at staging, before drawing, and after encoding.
 assert.equal(calls,12);await encoder.finish(4);assert.equal(browser.listeners(),0);
});

test('finish refuses a late error, trailing chunk, queued frame or lost encoder',async()=>{
 for(const fault of ['lateError','trailingChunk','pendingQueue','loseEncoder']){
  const browser=mock(),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
  await encoder.frame(fixture());browser[fault]();
  await assert.rejects(encoder.finish(1),/failed browser encoder/);
  assert.equal(browser.counts().closed,1);assert.equal(browser.flushes(),0);
 }
});

test('normalized codec/profile, acceleration and stream settings must match before configure',async()=>{
 for(const change of [{codec:'avc1.42001f'},{hardwareAcceleration:'prefer-hardware'},{width:1280},{framerate:30},{avc:{format:'avc'}}]){
  let draws=0;const browser=mock({normalise:config=>({...config,...change}),draw:()=>draws++});
  await assert.rejects(observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)}),/Supported encoder configuration changed/);
  assert.equal(draws,0);assert.equal(browser.counts().closed,0);
 }
});

test('absent colour stays omitted at draw and replay watermark survives its return',async()=>{
 const original=JSON.parse(fixture()),colour=original.records.find(row=>row.channel==='cheerlights.color');colour.value='#112233';
 const full=Buffer.from(JSON.stringify(original)),partial=Buffer.from(JSON.stringify({...original,records:original.records.filter(row=>row.channel!=='cheerlights.color')}));
 let calls=0;
 const browser=mock({draw:snapshot=>{if(calls++===1){assert.equal(snapshot.records.length,17);assert(!snapshot.records.some(row=>row.channel==='cheerlights.color'));}}});
 const encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 await encoder.frame(full);const omitted=await encoder.frame(partial);assert(omitted.observationBytes.equals(partial));
 const earlier=Date.parse(colour.observed_at)-1;colour.observed_at=new Date(earlier).toISOString();colour.expires_at=earlier+90000;
 await assert.rejects(encoder.frame(Buffer.from(JSON.stringify(original))),/Replayed|Conflicting/);
 assert.equal(calls,2);assert.equal(browser.counts().closed,1);
});

test('real-observation path preserves every source timestamp and encoded identity',async()=>{
 const bytes=fixture(),original=JSON.parse(bytes);let calls=0;
 const browser=mock({draw:snapshot=>{assert.equal(JSON.stringify(snapshot),JSON.stringify(original));calls++;}});
 const encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 const frame=await encoder.frame(bytes);assert.equal(calls,1);assert(frame.observationBytes.equals(bytes));assert.equal(frame.header.pts_us,0);assert(frame.header.keyframe);
 assert.deepEqual(await encoder.finish(1),{frames:1,bytes:5});assert.deepEqual(browser.counts(),{closed:1,framesClosed:1});
 await assert.rejects(encoder.frame(bytes),/closed/);
});

test('stale original timestamps are refused before drawing; no generated freshness',async()=>{
 const bytes=JSON.parse(fixture());for(const row of bytes.records){row.observed_at=new Date(Date.now()-100000).toISOString();row.expires_at=Date.parse(row.observed_at)+90000;}
 let calls=0;const browser=mock({draw:()=>{calls++;}}),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 await assert.rejects(encoder.frame(Buffer.from(JSON.stringify(bytes))),/Expired/);assert.equal(calls,0);assert.equal(browser.counts().closed,1);
});

test('source expiry during actual encode/output refuses output and closes codec',async()=>{
 const bytes=fixture(),expiry=JSON.parse(bytes).records[0].expires_at;let expired=false;
 const browser=mock({afterOutput:()=>{expired=true;}}),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow:()=>expired?{earliest:expiry,latest:expiry}:clockNow(),signal:AbortSignal.timeout(2000)});
 await assert.rejects(encoder.frame(bytes),/Expired/);assert.equal(browser.counts().closed,1);await assert.rejects(encoder.finish(1),/failed/);
});

test('asynchronous four-frame output completes without a codec drain',async()=>{
 const bytes=fixture(),browser=mock({outputDelay:5}),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 assert.equal((await encoder.frames([bytes,bytes,bytes,bytes])).length,4);assert.equal(browser.flushes(),0);await encoder.finish(4);assert.equal(browser.counts().closed,1);
});

test('native error and missing batch output fail closed without a flush fallback',async()=>{
 for(const options of [{outputDelay:1,outputError:true},{dropOutput:true,fastTimeout:true}]){
  const browser=mock(options),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
  await assert.rejects(encoder.frame(fixture()),/native encode failed|output late/);assert.equal(browser.flushes(),0);assert.equal(browser.counts().closed,1);await assert.rejects(encoder.finish(1),/failed/);
 }
});

test('cached snapshots are revalidated and same-time conflicts cannot replace observed state',async()=>{
 const bytes=fixture(),browser=mock(),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 await encoder.frame(bytes);await encoder.frame(bytes);
 const changed=JSON.parse(bytes);changed.records.find(r=>r.channel==='heating.demand').value='on';
 await assert.rejects(encoder.frame(Buffer.from(JSON.stringify(changed))),/conflicting/);assert.equal(browser.counts().closed,1);
});

test('four-frame batch preserves observation bindings and rejects queue expansion',async()=>{
 const bytes=fixture(),browser=mock(),encoder=await observedEncoder({...browser,sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});
 const frames=await encoder.frames([bytes,bytes,bytes,bytes]);assert.deepEqual(frames.map(f=>f.header.pts_us),[0,50000,100000,150000]);
 assert(frames.every(f=>f.observationBytes.equals(bytes)));assert.deepEqual(await encoder.finish(4),{frames:4,bytes:20});
 const denied=await observedEncoder({...mock(),sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)});await assert.rejects(denied.frames([bytes,bytes,bytes,bytes,bytes]),/four-frame/);
});

test('bound renderer identity and actual player timestamps reach the draw path',async()=>{
 const bytes=fixture(),player=playerSnapshot({playlist:[{id:'accepted',title:'After the Workbench',durationSeconds:55.333}],positionSeconds:0,playing:true,levels:[.2,.3]});
 let drawn=null;const browser=mock({draw:(_,__,p)=>{drawn=JSON.parse(JSON.stringify(p));}});
 const encoder=await observedEncoder({...browser,sceneSha256:source,rendererBindingSha256:'b'.repeat(64),clockNow,signal:AbortSignal.timeout(2000)});
 const frame=(await encoder.frames([bytes],{playback:[player]}))[0];assert.deepEqual(drawn,player);assert.equal(frame.header.source_sha256,'b'.repeat(64));await encoder.finish(1);
});

test('unsupported encoder and missing diagnostic mode/signal fail before useful work',async()=>{
 await assert.rejects(observedEncoder({...mock({supports:false}),sceneSha256:source,clockNow,signal:AbortSignal.timeout(2000)}),/unavailable/);
 await assert.rejects(withOfflineRoomCapture(()=>{}, {observedDiagnostic:true,sceneBundle:Buffer.from('x'),renderBenchmark:true}),/abort signal/);
 await assert.rejects(withOfflineRoomCapture(()=>{}, {observedDiagnostic:true,signal:AbortSignal.timeout(1000)}),/draw candidate/);
});
