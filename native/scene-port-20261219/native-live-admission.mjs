// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Original source/clock/replay/video gates for the native renderer. No network,
// source activation, synthetic observations or production authority here.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {freshObservation,VideoAdmission,qualificationLimits,frameDurationUs,MAX_LAG_MS} from '../../scripts/browser-room-transport.mjs';
import {acceptRoomRecord} from '../../public/room-contract.js';
import {validatedPlayerSnapshot} from '../../public/room-player-display.js';
const hash=b=>createHash('sha256').update(b).digest('hex');
const finite=x=>typeof x==='number'&&Number.isFinite(x);

export class NativeLiveAdmission {
 #binding;#clock;#local;#mono;#origin;#frames;#frameUs;#video;#staged=new Map();#rows=new Map();#next=0;#output=0;#ack=0;#failed=false;#ended=false;#lastDraw;
 constructor({rendererBindingSha256,originMonoMs,clockNow,monoNow,wallNow=Date.now,mode='ten-minute-qualification'}){
  assert(/^[a-f0-9]{64}$/.test(rendererBindingSha256),'Frozen renderer manifest required');
  assert(typeof clockNow==='function'&&typeof monoNow==='function'&&typeof wallNow==='function');
  const now=monoNow();assert(finite(now)&&finite(originMonoMs)&&originMonoMs<=now&&now-originMonoMs<=MAX_LAG_MS,'Conservative once-only native origin required');
  this.#binding=rendererBindingSha256;this.#clock=clockNow;this.#mono=monoNow;this.#local=wallNow;this.#origin=originMonoMs;this.#lastDraw=originMonoMs;
  this.#frames=qualificationLimits(mode).frames;this.#frameUs=frameDurationUs(mode);this.#video=new VideoAdmission(rendererBindingSha256,originMonoMs,{mode});
 }
 #guard(fn){assert(!this.#failed&&!this.#ended,'Native admission already failed/ended');try{return fn();}catch(e){this.#failed=true;throw e;}}
 #check(bytes,expected,watermarks=this.#staged){
  // ONE bounded remote-clock proof is shared by every row in each validation.
  // Preserve the original separate local-clock freshness requirement because
  // original scene math uses Date.now; never translate/retimestamp observations.
  const bounds=this.#clock(),observed=freshObservation(bytes,bounds,expected),wall=this.#local();
  assert(finite(wall));freshObservation(bytes,{earliest:wall-1,latest:wall+1},observed.sha256);
  assert(observed.snapshot.records.every(row=>acceptRoomRecord(watermarks.get(row.channel),row,bounds.earliest)),'Replayed or conflicting source observation');
  return {...observed,bounds};
 }
 stage(observationBytes,playback=null){return this.#guard(()=>{
  assert(Buffer.isBuffer(observationBytes)&&this.#rows.size<4&&this.#next<this.#frames,'Four TOTAL outstanding native frames');
  const bytes=Buffer.from(observationBytes),observation=this.#check(bytes),sequence=this.#next;
  const player=playback===null?null:validatedPlayerSnapshot(playback);assert(playback===null||player,'Validated original playback clock required');
  const row={sequence,bytes,sha256:observation.sha256,playback:player===null?null:structuredClone(player),drawn:false,encoded:false,started:null,wireSha:null,watermarks:new Map(this.#staged)};
  for(const record of observation.snapshot.records)this.#staged.set(record.channel,Object.freeze({...record}));
  this.#rows.set(sequence,row);this.#next++;
  return {sequence,seconds:sequence*this.#frameUs/1000000,observation_sha256:row.sha256};
 });}
 beforeDraw(sequence,translate){return this.#guard(()=>{
  const row=this.#rows.get(sequence);assert(row&&!row.drawn&&typeof translate==='function','Exactly one state draw per frame');
  assert(sequence===this.#output||this.#rows.get(sequence-1)?.drawn,'Native draws must remain ordered');
  let observed=this.#check(row.bytes,row.sha256,row.watermarks);const before=this.#mono();
  const frameMs=sequence*this.#frameUs/1000,seconds=sequence*this.#frameUs/1000000;
  // Keep the cadence guard on exact integral milliseconds. A seconds roundtrip
  // can put an on-time frame fractionally in the future; never add a tolerance.
  assert(finite(before)&&before>=this.#lastDraw&&before-this.#origin>=frameMs&&before-this.#origin-frameMs<=MAX_LAG_MS,'Late or discontinuous native draw');
  // Translation runs ORIGINAL scene state math, not a second hand-written map.
  // Supply owned copies: a caller cannot mutate the retained source/playback.
  const wire=translate(structuredClone(observed.snapshot),seconds,row.playback===null?null:structuredClone(row.playback));
  assert(Buffer.isBuffer(wire)&&wire.length>=32&&wire.length<=16777216&&wire.readUInt32LE()===wire.length-4,'Bounded native state wire required');
  assert.equal(wire.toString('ascii',4,8),'ARF2');assert.equal(wire.readUInt32LE(8),sequence);assert.equal(wire.readDoubleLE(12),seconds);
  observed=this.#check(row.bytes,row.sha256,row.watermarks);
  const after=this.#mono();assert(finite(after)&&after>=before&&after-before<=MAX_LAG_MS,'Native state preparation exceeded timing guard');
  row.started=before;row.wireSha=hash(wire);row.drawn=true;this.#lastDraw=before;
  return {wire:Buffer.from(wire),state_wire_sha256:row.wireSha,observation_sha256:row.sha256,sequence,render_started_mono_ms:before};
 });}
 encoded({sequence,payload,keyframe,stateWireSha256}){return this.#guard(()=>{
  const row=this.#rows.get(sequence);assert(row&&row.drawn&&!row.encoded&&sequence===this.#output,'Native output order changed');
  assert.equal(stateWireSha256,row.wireSha,'Native state/output binding changed');
  assert(Buffer.isBuffer(payload)&&payload.length>0&&payload.length<=16777216);
  const bytes=Buffer.from(payload),after=this.#mono(),observed=this.#check(row.bytes,row.sha256,row.watermarks);
  const header={schema:1,kind:'video',sequence,pts_us:sequence*this.#frameUs,duration_us:this.#frameUs,keyframe,source_sha256:this.#binding,observation_sha256:row.sha256,payload_sha256:hash(bytes)};
  this.#video.accept({header,payload:bytes},row.bytes,observed.bounds,{renderStartedMonoMs:row.started,admittedMonoMs:after});
  row.encoded=true;this.#output++;
  return {header,payload:bytes,observationBytes:Buffer.from(row.bytes),render_started_mono_ms:row.started,encoded_mono_ms:after,output_lag_ms:after-this.#origin-sequence*this.#frameUs/1000};
 });}
 targetAck({sequence,pts_us,lag_ms}){return this.#guard(()=>{
  const row=this.#rows.get(sequence);assert(row?.encoded&&sequence===this.#ack&&pts_us===sequence*this.#frameUs,'Missing/reordered target ACK');
  assert(finite(lag_ms)&&lag_ms>=0&&lag_ms<=MAX_LAG_MS,'Target admission lag guard');
  this.#rows.delete(sequence);this.#ack++;return {sequence};
 });}
 finish(expectedFrames){return this.#guard(()=>{
  assert(expectedFrames===this.#frames&&this.#next===expectedFrames&&this.#output===expectedFrames&&this.#ack===expectedFrames&&this.#rows.size===0,'All finite frames and target ACKs required');
  const result=this.#video.finish(expectedFrames);this.#ended=true;return result;
 });}
 abort(){this.#failed=true;this.#rows.clear();}
}
