// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite diagnostic adapter, not production admission. Original observation
// bytes/timestamps enter the browser unchanged. No broker or transport access.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
import {freshObservation,encodePacket,FRAME_US,MAX_LAG_MS,MAX_ENCODED_BYTES,qualificationLimits} from './browser-room-transport.mjs';
import {acceptRoomRecord} from '../public/room-contract.js';
import {validatedPlayerSnapshot} from '../public/room-player-display.js';
import {validateDrawCounters} from './room-render-benchmark.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex');

export async function observedEncoder({evaluate,sceneSha256,rendererBindingSha256=sceneSha256,clockNow,signal,mode='diagnostic',onActiveDeadline}){
 assert(mode==='diagnostic'||mode==='ten-minute-qualification','Browser encoder supports only legacy browser profiles; native10 requires the native encoder');
 const limits=qualificationLimits(mode);
 assert(mode==='diagnostic'||typeof onActiveDeadline==='function','Independent active browser cutoff required');
 assert(typeof evaluate==='function'&&typeof clockNow==='function','Private evaluator and bounded source clock required');
 assert(/^[a-f0-9]{64}$/.test(sceneSha256),'Exact scene source required');
 assert(/^[a-f0-9]{64}$/.test(rendererBindingSha256),'Exact renderer/source manifest required');
 assert(signal instanceof AbortSignal,'Finite abort signal required');signal.throwIfAborted();
 const config={codec:'avc1.420028',width:1920,height:1080,bitrate:6000000,framerate:20,latencyMode:'realtime',hardwareAcceleration:'prefer-software',avc:{format:'annexb'}};
 const opened=await evaluate(`(async()=>{
  if(window.__ambientObservedEncoder)throw Error('Observed encoder already owned');
  const config=${JSON.stringify(config)},supported=await VideoEncoder.isConfigSupported(config);
  if(!supported.supported)throw Error('Original software AVC configuration unavailable');
  for(const key of Object.keys(config)){
   if(JSON.stringify(supported.config?.[key])!==JSON.stringify(config[key]))throw Error('Supported encoder configuration changed: '+key);
  }
  const canvas=document.querySelector('#room'),gl=canvas?.getContext('webgl2');
  if(!gl||gl.isContextLost())throw Error('Live room WebGL context required');
  const state={encoder:null,failure:null,chunks:[],bytes:0,queuedBytes:0,next:0,onOutput:null,onError:null,canvas,gl,onContextLost:null};
  state.onContextLost=()=>{state.failure=Error('Room WebGL context lost');state.onError?.(state.failure);};
  const encoder=new VideoEncoder({error:error=>{state.failure=error;state.onError?.(error);},output:chunk=>{
   state.bytes+=chunk.byteLength;state.queuedBytes+=chunk.byteLength;
   if(state.bytes>${limits.videoBytes}||state.queuedBytes>16777216){state.failure=Error('Encoded reply overflow');state.onError?.(state.failure);return;}
   const bytes=new Uint8Array(chunk.byteLength);chunk.copyTo(bytes);state.chunks.push({bytes,timestamp:chunk.timestamp,type:chunk.type});
   if(state.chunks.length>4){state.failure=Error('Four-frame output queue exceeded');state.onError?.(state.failure);return;}
   state.onOutput?.();
  }});
  try{encoder.configure(supported.config);state.encoder=encoder;canvas.addEventListener('webglcontextlost',state.onContextLost);window.__ambientObservedEncoder=state;return {config:supported.config};}
  catch(error){if(encoder.state!=='closed')encoder.close();throw error;}
 })()`);
 for(const key of Object.keys(config))assert.deepEqual(opened.config[key],config[key],'Supported encoder configuration changed: '+key);
 let next=0,total=0,busy=false,closed=false,failed=false,started=null,activeTimer=null;const previous=new Map();
 const close=async()=>{
  clearTimeout(activeTimer);
  signal.removeEventListener('abort',abort);
  if(closed)return;closed=true;
  await evaluate(`(()=>{const s=window.__ambientObservedEncoder;if(s){s.canvas.removeEventListener('webglcontextlost',s.onContextLost);if(s.encoder.state!=='closed')s.encoder.close();}delete window.__ambientObservedEncoder;return true;})()`);
 };
 const abort=()=>{failed=true;void close().catch(()=>{});};
 signal.addEventListener('abort',abort,{once:true});
 if(signal.aborted){await close();signal.throwIfAborted();}
 const check=bytes=>{
  signal.throwIfAborted();
  const bounds=clockNow(),original=freshObservation(bytes,bounds);
  assert(original.snapshot.records.every(row=>acceptRoomRecord(previous.get(row.channel),row,bounds.earliest)),'Replayed or conflicting source observation');
  // The unchanged scene uses its own Date.now. Requiring BOTH clocks to find
  // every record fresh is conservative and never rewrites the source clock.
  const now=Date.now();freshObservation(bytes,{earliest:now-1,latest:now+1},original.sha256);
  return {...original,bounds};
 };
 const frames=async(observationBytesArray,{playback=null}={})=>{
   assert(!closed&&!failed&&!busy,'Encoder closed, failed or concurrent frame');busy=true;
   try{
    assert(Array.isArray(observationBytesArray)&&observationBytesArray.length>0&&observationBytesArray.length<=4,'Original four-frame encoder batch guard required');
    assert(playback===null||Array.isArray(playback)&&playback.length===observationBytesArray.length,'Per-frame playback metadata required');
    const players=playback===null?observationBytesArray.map(()=>null):playback.map(p=>p===null?null:validatedPlayerSnapshot(p));
    assert(Buffer.byteLength(JSON.stringify(players))<=16384,'Playback metadata exceeds room message guard');
    const staged=new Map(previous),inputs=observationBytesArray.map(observationBytes=>{
     assert(Buffer.isBuffer(observationBytes),'Original observation bytes required');
     const bytes=Buffer.from(observationBytes),observation=check(bytes);
     for(const row of observation.snapshot.records){assert(acceptRoomRecord(staged.get(row.channel),row,observation.bounds.earliest),'Conflicting within-batch observation');staged.set(row.channel,row);}
     return {bytes,observation};
    });
    assert(next+inputs.length<=limits.frames,'Finite qualification frame bound required');
    if(started===null){
     started=performance.now();
     if(mode==='ten-minute-qualification'){
      activeTimer=setTimeout(()=>{failed=true;onActiveDeadline();},limits.activeMs);
      activeTimer.unref?.();
     }
    }
    const deadline=started+next*50,wait=deadline-performance.now();
    if(wait>0)await delay(wait,undefined,{signal});
    for(const input of inputs)check(input.bytes);
    const before=performance.now();assert(before-deadline<=MAX_LAG_MS,'Frame input late');
    assert(mode==='diagnostic'||before-started<=limits.activeMs,'Finite active deadline exceeded');
    const index=next;
    const result=await evaluate(`(async()=>{
     const s=window.__ambientObservedEncoder;if(!s||s.failure)throw s?.failure??Error('Encoder absent');
     const validateDrawCounters=${validateDrawCounters.toString()};
     if(s.next!==${index}||s.chunks.length)throw Error('Encoder sequence/queue mismatch');
     const inputs=${JSON.stringify(inputs.map(input=>input.observation.snapshot))};
     if(s.started===undefined)s.started=performance.now();
     for(let offset=0;offset<inputs.length;offset++){
      const sequence=${index}+offset,wait=s.started+sequence*50-performance.now();
      if(wait>0)await new Promise(resolve=>setTimeout(resolve,wait));
      if(performance.now()-s.started-sequence*50>2000)throw Error('Browser render input late');
      const players=${JSON.stringify(players)};
      if(s.failure||s.gl.isContextLost())throw s.failure??Error('Room WebGL context lost');
      const drawn=__ambientRoomCapture.benchmarkFrame(inputs[offset],sequence/20,players[offset]);
      validateDrawCounters(drawn);
      if(drawn.gpu_completion_barrier!==true)throw Error('Completed GPU measurement required');
      if(s.failure||s.gl.isContextLost())throw s.failure??Error('Room WebGL context lost');
      const frame=new VideoFrame(s.canvas,{timestamp:sequence*50000,duration:50000});
      try{s.encoder.encode(frame,{keyFrame:sequence===0});}finally{frame.close();}
     }
     // Never more than the original four submitted-not-output frames. Draining
     // the codec every batch costs real pipeline latency: await this batch's
     // actual output events instead, with the unchanged two-second cutoff.
     if(s.chunks.length<inputs.length){
      let timer;
      try{await new Promise((resolve,reject)=>{
       s.onError=reject;s.onOutput=()=>{if(s.failure)reject(s.failure);else if(s.chunks.length===inputs.length)resolve();};
       timer=setTimeout(()=>reject(Error('Encoded batch output late')),2000);
       if(s.failure)reject(s.failure);else if(s.chunks.length===inputs.length)resolve();
      });}finally{clearTimeout(timer);s.onOutput=null;s.onError=null;}
     }
     if(s.failure||s.gl.isContextLost())throw s.failure??Error('Room WebGL context lost');
     if(s.chunks.length!==inputs.length)throw Error('Exactly one chunk per submitted frame required');
     const output=s.chunks.splice(0).map((chunk,offset)=>{
      if(chunk.timestamp!==(${index}+offset)*50000)throw Error('Output timestamp changed');
      let binary='';for(let i=0;i<chunk.bytes.length;i+=16384)binary+=String.fromCharCode(...chunk.bytes.subarray(i,i+16384));
      return {timestamp:chunk.timestamp,type:chunk.type,bytes:chunk.bytes.length,data:btoa(binary)};
     });s.queuedBytes=0;s.next+=inputs.length;return output;
    })()`);
    const after=performance.now();for(const input of inputs)check(input.bytes);
    assert(after-deadline<=MAX_LAG_MS&&after-before<=MAX_LAG_MS,'Encoded frame late');
    assert(mode==='diagnostic'||after-started<=limits.activeMs,'Finite active deadline exceeded');
    assert.equal(result.length,inputs.length);
    const output=result.map((result,offset)=>{
     const sequence=index+offset,{bytes,observation}=inputs[offset];
     assert.equal(result.timestamp,sequence*FRAME_US);assert(['key','delta'].includes(result.type));
     const payload=Buffer.from(result.data,'base64');assert.equal(payload.length,result.bytes);
     assert(payload.length>0&&payload.length<=MAX_ENCODED_BYTES&&total+payload.length<=limits.videoBytes,'Encoded reply overflow');
     const header={schema:1,kind:'video',sequence,pts_us:sequence*FRAME_US,duration_us:FRAME_US,keyframe:result.type==='key',source_sha256:rendererBindingSha256,observation_sha256:observation.sha256,payload_sha256:sha(payload)};
     assert(sequence!==0||header.keyframe,'Initial keyframe absent');total+=payload.length;
     return {header,payload,packet:encodePacket(header,payload),observationBytes:bytes,render_started_mono_ms:before,encoded_mono_ms:after,output_lag_ms:after-(started+sequence*50)};
    });
    next+=inputs.length;for(const [channel,row]of staged)previous.set(channel,row);
    return output;
   }catch(error){failed=true;await close().catch(()=>{});throw error;}
   finally{busy=false;}
 };
 return {
  config,sceneSha256,rendererBindingSha256,frames,
  async frame(bytes){return (await frames([bytes]))[0];},
  async finish(expectedFrames){
   try{assert(!busy&&!failed&&!closed&&next===expectedFrames&&next>0,'Incomplete or failed encoder');
    signal.throwIfAborted();
    await evaluate(`(()=>{
     const s=window.__ambientObservedEncoder;
     if(s&&s.gl.isContextLost())throw s.failure??Error('Room WebGL context lost');
     if(!s||s.failure||s.next!==${expectedFrames}||s.chunks.length||s.encoder.state!=='configured'
       ||(s.encoder.encodeQueueSize!==undefined&&s.encoder.encodeQueueSize!==0))throw Error('Incomplete or failed browser encoder');
     // Inspect and close in one browser task; do not discard a trailing callback
     // between a separate state read and closure, or flush an unbounded queue.
     s.canvas.removeEventListener('webglcontextlost',s.onContextLost);s.encoder.close();delete window.__ambientObservedEncoder;return true;
    })()`);
    clearTimeout(activeTimer);closed=true;return {frames:next,bytes:total};
   }finally{await close();}
  },
  close,
 };
}
