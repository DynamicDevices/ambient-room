// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Typed controller for the shared native worker. No sources or networking.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {once} from 'node:events';
import {nativeMonoMs} from './native-clock-sample.mjs';
import {guardedUnit,sha} from './guarded-unit.mjs';
import {PacketDecoder,encodePacket,qualificationLimits,frameDurationUs} from '../../scripts/browser-room-transport.mjs';
import {FourReplyInbox} from './four-reply-inbox-20261218.mjs';
import {abortable,onAbort,writeBytes} from './finite-io.mjs';
export {nativeMonoMs} from './native-clock-sample.mjs';
export async function admitReadyWorker(identity,ready,onReady,prepare=async()=>{}){
 assert.equal(ready.header.kind,'worker_ready');assert.equal(ready.payload.length,0);assert(BigInt(ready.header.native_ready_us)<=process.hrtime.bigint()/1000n);
 await onReady({identity,ready:ready.header});
 await prepare();
}
export async function withNativeSceneWorker({out,onReady=async()=>{},signal,cleanupSignal},body){
 signal?.throwIfAborted();
 const config=JSON.parse(await readFile(out+'/worker-config.json')),limits=qualificationLimits(config.mode);
 const frameUs=frameDurationUs(config.mode);
 let result;
 const deadline=config.local_deadline_us?Number(BigInt(config.local_deadline_us))/1000:null;
 const seconds=deadline===null?(config.mode==='diagnostic'?170:770):Math.min(config.mode==='diagnostic'?170:770,Math.floor((deadline-nativeMonoMs())/1000)-12);
 const unit=await guardedUnit({out,name:'live-shared-native-worker',tool:process.execPath,args:['--max-old-space-size=256',import.meta.dirname+'/native-scene-worker.mjs',out+'/worker-config.json'],sharedWorker:true,encodedVideo:true,outputPath:out+'/worker-wire.bin',seconds,wholeDeadlineMonoMs:deadline,signal,cleanupSignal,feed:async(child,identity,acceptCompletion,workSignal)=>{
  const inbox=new FourReplyInbox(new PacketDecoder()),rows=new Map();let sequence=0,ack=0,begun=false,finished=false;
  const fail=e=>inbox.fail(e),write=(header,payload)=>writeBytes(child.stdin,encodePacket(header,payload),workSignal);
  const off=onAbort(workSignal,fail),next=()=>{const p=abortable(inbox.next(),workSignal);p.catch(()=>{});return p;};
  try{
  child.stdout.on('data',bytes=>inbox.push(bytes));child.once('error',fail);child.once('close',()=>{if(!finished)fail(Error('Native worker exited before controller acceptance'));});
  await writeBytes(child.stdin,'GONATIVE\n',workSignal);
  const ready=await next();await admitReadyWorker(identity,ready,onReady,async()=>{
   const required=Boolean(config.live_production)&&config.mode==='native-ten-minute-10fps';
   assert.equal(ready.header.live_prepare_required,required);
   if(required){
    await write({schema:1,kind:'prepare_live'});
    const reply=await next();assert.equal(reply.header.kind,'worker_live_prepared');
    assert.equal(reply.header.frames,0);assert.equal(reply.payload.length,0);
   }
  });
  const api={
   identity,ready:ready.header,
   async begin({originUs,clock,rendererBindingSha256}){
    assert(!begun&&!finished);begun=true;
    await write({schema:1,kind:'begin',origin_us:String(originUs),clock,renderer_binding_sha256:rendererBindingSha256});
    const reply=await next();assert.equal(reply.header.kind,'begun');assert.equal(reply.header.origin_us,String(originUs));
   },
   async frame(observationBytes,playback=null){
    assert(begun&&!finished&&sequence<limits.frames&&rows.size<4,'Four TOTAL outstanding frames including target ACKs');
    const id=sequence++,bytes=Buffer.from(observationBytes);rows.set(id,{observation:bytes,encoded:false});
    const response=next();await write({schema:1,kind:'frame',sequence:id,playback},bytes);const reply=await response;
    assert.equal(reply.header.kind,'encoded');const h=reply.header.video;
    assert.equal(h.sequence,id);assert.equal(h.pts_us,id*frameUs);assert.equal(h.duration_us,frameUs);assert.equal(h.payload_sha256,sha(reply.payload));assert.equal(h.observation_sha256,sha(bytes));if(id===0)assert(h.keyframe);
    rows.get(id).encoded=true;
    return {header:h,payload:reply.payload,observationBytes:bytes,output_lag_ms:reply.header.output_lag_ms,state_wire_sha256:reply.header.state_wire_sha256,local_ack:reply.header.local_ack??null};
   },
   async targetAck(row){
    assert(!finished&&row.sequence===ack&&row.pts_us===ack*frameUs&&rows.get(ack)?.encoded);
    assert(Number.isFinite(row.lag_ms)&&row.lag_ms>=0&&row.lag_ms<=2000);
    await write({schema:1,kind:'ack',sequence:ack,pts_us:row.pts_us,lag_ms:row.lag_ms});rows.delete(ack++);
   },
   async finish(){
    assert(!finished&&sequence===limits.frames&&ack===limits.frames&&rows.size===0);
    await write({schema:1,kind:'finish',frames:limits.frames});const reply=await next();assert.equal(reply.header.kind,'worker_complete');assert(reply.header.result.complete&&reply.header.result.frames===limits.frames);finished=true;inbox.end();acceptCompletion();return reply.header.result;
   },
  };
  result=await abortable(body(api),workSignal);assert(finished,'Controller must accept the entire finite worker before completion');
  }finally{off();}
 }});
 return {result,unit};
}
