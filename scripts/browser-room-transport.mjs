// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Diagnostic-only transport primitives: no connections, retiming or admission
// to production. Callers must still prove the reader, renderer and guest gates.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {TextDecoder} from 'node:util';
import {roomSnapshot,ROOM_MAX_SNAPSHOT_BYTES,LIVE_ROOM_CHANNELS,acceptRoomRecord} from '../public/room-contract.js';

export const MAX_ENCODED_BYTES=16*1024*1024;
export const FRAME_US=50000;
export const NATIVE10_MODE='native-ten-minute-10fps';
export function frameDurationUs(mode='diagnostic'){
 qualificationLimits(mode);return mode===NATIVE10_MODE?100000:FRAME_US;
}
export const MAX_LAG_MS=2000;
// Exact signed modes, never caller-selected frame/byte/deadline overrides.
export function qualificationLimits(mode='diagnostic'){
 assert(typeof mode==='string'&&['diagnostic','ten-minute-qualification',NATIVE10_MODE].includes(mode),'Known finite qualification mode required');
 if(mode===NATIVE10_MODE)return Object.freeze({mode,frames:6000,videoBytes:450000000,activeMs:602000,browserMs:780000,guestSeconds:900});
 return Object.freeze(mode==='diagnostic'
  ?{mode,frames:320,videoBytes:MAX_ENCODED_BYTES,activeMs:16000,browserMs:180000,guestSeconds:180}
  :{mode,frames:12000,videoBytes:450000000,activeMs:602000,browserMs:780000,guestSeconds:900});
}
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const finite=x=>typeof x==='number'&&Number.isFinite(x);
const digest=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const decoder=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});

function strictJSON(bytes){
 const text=decoder.decode(bytes),value=JSON.parse(text),stack=[];
 // JSON.parse first establishes valid grammar. Scan its tokens iteratively to
 // retain duplicate-key evidence (including escaped aliases) before returning.
 const tokens=text.matchAll(/"(?:\\[\s\S]|[^"\\])*"|[{}\[\]:,]|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null/g);
 for(const [token] of tokens){
  if(token==='{')stack.push({keys:new Set(),key:true});
  else if(token==='[')stack.push(null);
  else if(token==='}'||token===']')stack.pop();
  else if(token===':'){if(stack.at(-1))stack.at(-1).key=false;}
  else if(token===','){if(stack.at(-1))stack.at(-1).key=true;}
  else if(token[0]==='"'&&stack.at(-1)?.key){
   const key=JSON.parse(token),frame=stack.at(-1);
   assert(!frame.keys.has(key),'Duplicate JSON key');frame.keys.add(key);
  }
 }
 return value;
}

// One timestamp from the remote side was sampled somewhere in this local
// round trip. Keep the whole offset interval, never assume equal host clocks.
export function clockBounds({sentWallMs,receivedWallMs,sentMonoMs,receivedMonoMs,remoteWallMs}){
 assert([sentWallMs,receivedWallMs,sentMonoMs,receivedMonoMs,remoteWallMs].every(finite),'Finite clock proof required');
 const elapsed=receivedMonoMs-sentMonoMs,wallElapsed=receivedWallMs-sentWallMs;
 assert(elapsed>=0&&elapsed<=MAX_LAG_MS,'Clock uncertainty exceeds lag guard');
 assert(wallElapsed>=0&&Math.abs(elapsed-wallElapsed)<=1,'Clock changed during exchange');
 // Date.now has millisecond resolution: include its rounding uncertainty.
 assert(elapsed+2<=MAX_LAG_MS,'Rounded clock uncertainty exceeds lag guard');
 return Object.freeze({lowerMs:remoteWallMs-receivedWallMs-1,upperMs:remoteWallMs-sentWallMs+1,
  anchorWallMs:receivedWallMs,anchorMonoMs:receivedMonoMs});
}

export function remoteNowBounds(clock,{wallMs,monoMs}){
 assert(clock&&[clock.lowerMs,clock.upperMs,clock.anchorWallMs,clock.anchorMonoMs,wallMs,monoMs].every(finite),'Clock proof missing');
 assert(clock.upperMs>=clock.lowerMs&&clock.upperMs-clock.lowerMs<=MAX_LAG_MS,'Invalid clock interval');
 const elapsed=monoMs-clock.anchorMonoMs;
 assert(elapsed>=0&&Math.abs((wallMs-clock.anchorWallMs)-elapsed)<=1,'Clock discontinuity or suspend');
 return {earliest:wallMs+clock.lowerMs,latest:wallMs+clock.upperMs};
}

// Preserve the original wire bytes/timestamps. Recheck this on every reuse,
// after render/encode and at the target, not only when the observation arrives.
export function freshObservation(bytes,{earliest,latest},expectedSha){
 assert(Buffer.isBuffer(bytes)&&bytes.length>0&&bytes.length<=ROOM_MAX_SNAPSHOT_BYTES,'Bounded snapshot bytes required');
 assert(finite(earliest)&&finite(latest)&&earliest<=latest,'Bounded current clock required');
 if(expectedSha!==undefined)assert(digest(expectedSha)&&sha(bytes)===expectedSha,'Observation identity mismatch');
 const value=strictJSON(bytes),snapshot=roomSnapshot(value,earliest);
 assert(snapshot,'Invalid room snapshot');
 const present=new Set(snapshot.records.map(row=>row.channel));
 assert(Object.keys(LIVE_ROOM_CHANNELS).filter(channel=>channel!=='cheerlights.color').every(channel=>present.has(channel)),
  'Complete required channel snapshot required');
 const expired=snapshot.records.filter(row=>row.expires_at<=latest);
 if(expired.length){
  const error=new Error('Expired or uncertain source state');
  // Retain the exact refusal reason without exposing household state values.
  // This is diagnostic evidence only: no timestamp or admission change.
  error.freshness={observation_sha256:sha(bytes),earliest_ms:earliest,latest_ms:latest,
   expired:expired.map(row=>({channel:row.channel,expires_at:row.expires_at}))};
  throw error;
 }
 return {snapshot,sha256:sha(bytes)};
}

// Header and payload are independently bounded before allocation. The header
// has no state values: only exact source/observation IDs and frame sequencing.
export function encodePacket(header,payload=Buffer.alloc(0)){
 assert(Buffer.isBuffer(payload)&&payload.length<=MAX_ENCODED_BYTES,'Encoded payload exceeds existing reply guard');
 const meta=Buffer.from(JSON.stringify(header));
 assert(meta.length>0&&meta.length<=ROOM_MAX_SNAPSHOT_BYTES,'Header exceeds room metadata guard');
 const sizes=Buffer.alloc(8);sizes.writeUInt32BE(meta.length);sizes.writeUInt32BE(payload.length,4);
 return Buffer.concat([sizes,meta,payload]);
}

// One acknowledgement for the existing at-most-four-frame encoder batch.
// Individual frame headers/checksums and total byte guards remain unchanged.
export function videoBatch(frames){
 assert(Array.isArray(frames)&&frames.length>0&&frames.length<=4,'Existing four-frame batch bound required');
 let bytes=0;
 const entries=frames.map(({header,payload})=>{
  assert(header?.kind==='video'&&Buffer.isBuffer(payload)&&payload.length>0,'Individual video frame required');
  bytes+=payload.length;assert(bytes<=MAX_ENCODED_BYTES,'Encoded batch overflow');
  return {header,bytes:payload.length};
 });
 return {header:{schema:1,kind:'video_batch',frames:entries},payload:Buffer.concat(frames.map(frame=>frame.payload))};
}

export class PacketDecoder {
 #prefix=Buffer.alloc(8);#used=0;#buffer=null;#failed=false;#ended=false;
 push(chunk){
  assert(!this.#failed&&!this.#ended,'Decoder already failed or ended');
  try{
   assert(Buffer.isBuffer(chunk),'Binary input required');
   assert(this.#used+chunk.length<=8+ROOM_MAX_SNAPSHOT_BYTES+MAX_ENCODED_BYTES,'Transport queue exceeds one bounded packet');
   let offset=0;
   if(this.#used<8){
    const take=Math.min(8-this.#used,chunk.length);chunk.copy(this.#prefix,this.#used,0,take);this.#used+=take;offset=take;
    if(this.#used<8)return null;
    const h=this.#prefix.readUInt32BE(0),p=this.#prefix.readUInt32BE(4);
    assert(h>0&&h<=ROOM_MAX_SNAPSHOT_BYTES&&p<=MAX_ENCODED_BYTES,'Invalid packet size');
    this.#buffer=Buffer.alloc(8+h+p);this.#prefix.copy(this.#buffer);
   }
   assert(this.#used+chunk.length-offset<=this.#buffer.length,'One packet per acknowledgement; no queued frames');
   chunk.copy(this.#buffer,this.#used,offset);this.#used+=chunk.length-offset;
   if(this.#used<this.#buffer.length)return null;
   const h=this.#buffer.readUInt32BE(0),header=strictJSON(this.#buffer.subarray(8,8+h));
   assert(header&&typeof header==='object'&&!Array.isArray(header),'Object header required');
   const payload=this.#buffer.subarray(8+h);this.#buffer=null;this.#used=0;
   return {header,payload};
  }catch(error){this.#failed=true;this.#buffer=null;this.#used=0;throw error;}
 }
 end(){this.#ended=true;assert(!this.#failed&&this.#used===0,'Failed or truncated transport');}
}

const videoFields=['schema','kind','sequence','pts_us','duration_us','keyframe','source_sha256','observation_sha256','payload_sha256'];
export class VideoAdmission {
 #source;#origin;#limits;#lastRender;#lastAdmitted;#next=0;#bytes=0;#failed=false;#ended=false;#watermarks=new Map();
 constructor(sourceSha,originMonoMs,{mode='diagnostic'}={}){
  assert(digest(sourceSha),'Exact renderer/source digest required');
  assert(finite(originMonoMs),'Session monotonic origin required');
  this.#limits=qualificationLimits(mode);this.#source=sourceSha;this.#origin=originMonoMs;this.#lastRender=originMonoMs;this.#lastAdmitted=originMonoMs;
 }
 accept({header:h,payload},observationBytes,nowBounds,{renderStartedMonoMs,admittedMonoMs}){
  assert(!this.#failed&&!this.#ended,'Video already failed or ended');
  try{
  assert(h&&Object.keys(h).length===videoFields.length&&videoFields.every(k=>Object.hasOwn(h,k)),'Exact video header required');
  assert(h.schema===1&&h.kind==='video'&&h.source_sha256===this.#source,'Wrong renderer/source');
  assert(Number.isSafeInteger(h.sequence)&&h.sequence===this.#next&&this.#next<this.#limits.frames,'Missing, reordered or excessive frame');
  const frameUs=frameDurationUs(this.#limits.mode);
  assert(h.pts_us===this.#next*frameUs&&h.duration_us===frameUs,'Wrong signed-profile timestamps');
  assert(typeof h.keyframe==='boolean'&&(this.#next!==0||h.keyframe),'First frame must be a keyframe');
  assert(Buffer.isBuffer(payload)&&payload.length>0&&payload.length<=MAX_ENCODED_BYTES&&this.#bytes+payload.length<=this.#limits.videoBytes,'Encoded reply overflow');
  assert(digest(h.payload_sha256)&&sha(payload)===h.payload_sha256,'Encoded payload identity mismatch');
  assert(finite(renderStartedMonoMs)&&finite(admittedMonoMs)&&admittedMonoMs>=renderStartedMonoMs&&admittedMonoMs-renderStartedMonoMs<=MAX_LAG_MS,'Late or discontinuous frame');
  const lag=admittedMonoMs-this.#origin-this.#next*frameUs/1000;
  assert(this.#limits.mode==='diagnostic'||admittedMonoMs-this.#origin<=this.#limits.activeMs,'Finite active deadline exceeded');
  assert(renderStartedMonoMs>=this.#lastRender&&admittedMonoMs>=this.#lastAdmitted
    &&lag>=0&&lag<=MAX_LAG_MS,'Out-of-cadence or backward frame');
  const {snapshot}=freshObservation(observationBytes,nowBounds,h.observation_sha256);
  assert(snapshot.records.every(row=>acceptRoomRecord(this.#watermarks.get(row.channel),row,nowBounds.earliest)),
    'Regressing or conflicting source observation');
  // Commit counters only after every check, including target-side freshness.
  for(const row of snapshot.records)this.#watermarks.set(row.channel,Object.freeze({...row}));
  this.#lastRender=renderStartedMonoMs;this.#lastAdmitted=admittedMonoMs;
  this.#next++;this.#bytes+=payload.length;
  return {sequence:h.sequence,pts_us:h.pts_us};
  }catch(error){this.#failed=true;throw error;}
 }
 finish(expectedFrames){this.#ended=true;assert(!this.#failed&&Number.isSafeInteger(expectedFrames)&&expectedFrames>0&&expectedFrames<=this.#limits.frames&&this.#next===expectedFrames,'Incomplete or failed video');return {frames:this.#next,bytes:this.#bytes};}
}
