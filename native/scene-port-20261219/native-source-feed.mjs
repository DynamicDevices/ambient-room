// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Latest original source bytes only; no unbounded snapshot or reply queue.
import assert from 'node:assert/strict';
import {sha} from './guarded-unit.mjs';
import {nativeMonoMs} from './native-clock-sample.mjs';
import {freshObservation} from '../../scripts/browser-room-transport.mjs';
import {acceptRoomRecord} from '../../public/room-contract.js';
export class NativeSourceFeed {
 constructor(clockNow,{monoNow=nativeMonoMs}={}){this.clockNow=clockNow;this.monoNow=monoNow;this.sequence=0;this.latest=null;this.watermarks=new Map();this.failed=null;this.maxGapMs=0;this.lastGaps=[];}
 accept({header:h,payload}){
  try{
   assert.deepEqual(Object.keys(h).sort(),['connected','kind','observation_sha256','schema','sequence'].sort());
   assert(h.schema===1&&h.kind==='source_state'&&h.connected===true&&h.sequence===this.sequence,'Source disconnected or stream reordered');
   assert(Buffer.isBuffer(payload)&&payload.length<=16384&&sha(payload)===h.observation_sha256,'Original source bytes changed');
   const now=this.clockNow(),{snapshot}=freshObservation(payload,now,h.observation_sha256);
   assert(snapshot.records.length===17&&!snapshot.records.some(r=>r.channel==='cheerlights.color'),'Private17 source scope');
   assert(snapshot.records.every(row=>acceptRoomRecord(this.watermarks.get(row.channel),row,now.earliest)),'Source watermark regression');
   for(const row of snapshot.records)this.watermarks.set(row.channel,Object.freeze({...row}));
   const receivedMonoMs=this.monoNow();
   if(this.latest){const gap=receivedMonoMs-this.latest.receivedMonoMs;this.maxGapMs=Math.max(this.maxGapMs,gap);this.lastGaps.push({sequence:h.sequence,gap_ms:gap});if(this.lastGaps.length>16)this.lastGaps.shift();}
   this.latest={header:h,payload:Buffer.from(payload),receivedMonoMs};this.sequence++;return this.latest;
  }catch(e){this.failed??=e;throw e;}
 }
 current(){
  if(this.failed)throw this.failed;
  assert(this.latest,'No original source received');
  const age=this.monoNow()-this.latest.receivedMonoMs;
  if(!(age>=0&&age<=2000)){const error=Error('Original source control-feed lease expired');error.source_timing={sequence:this.sequence,age_ms:age,max_gap_ms:this.maxGapMs,last_gaps:this.lastGaps};throw error;}
  freshObservation(this.latest.payload,this.clockNow(),this.latest.header.observation_sha256);
  return this.latest;
 }
}
