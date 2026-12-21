// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import test from 'node:test';
import {createHash} from 'node:crypto';
import {acceptedAacCycle,audioPacketCount,checkCopiedAudio} from './aac-copy-timeline.mjs';
const hash=b=>'SHA256:'+createHash('sha256').update(b).digest('hex');
function fixture(){
 const frames=[],packets=[];
 for(let i=0;i<49;i++){
  const payload=Buffer.from([i,2,3,4]),length=payload.length+7;
  const header=Buffer.from([255,241,76,128|(length>>11),length>>3,((length&7)<<5)|31,252]);
  frames.push(Buffer.concat([header,payload]));packets.push({pts:(i-1)*1024,dts:(i-1)*1024,duration:i===48?500:1024,size:4,data_hash:hash(payload)});
 }
 return {bytes:Buffer.concat(frames),packets};
}
test('padded loop omits preroll only, not the last content packet',()=>{
 const {bytes,packets}=fixture(),cycle=acceptedAacCycle(bytes,packets);
 assert.equal(cycle.frames.length,48);assert.equal(cycle.cycle_samples,49152);assert.equal(cycle.omitted_preroll,1);
});
test('ADTS payload changes, truncation and different sample rate are refused',()=>{
 const {bytes,packets}=fixture();
 const corrupt=Buffer.from(bytes);corrupt[8]^=1;assert.throws(()=>acceptedAacCycle(corrupt,packets));
 assert.throws(()=>acceptedAacCycle(bytes.subarray(0,-1),packets));
 const rate=Buffer.from(bytes);rate[2]^=4;assert.throws(()=>acceptedAacCycle(rate,packets));
});
test('600 seconds is exactly 28125 AAC packets; 60 seconds has explicit padding',()=>{
 assert.equal(audioPacketCount(600),28125);assert.equal(audioPacketCount(60),2813);
 assert.throws(()=>audioPacketCount(601));assert.throws(()=>audioPacketCount(NaN));
});
test('packet-copy proof enforces repeated payload identity and continuous sample clock',()=>{
 const {bytes,packets}=fixture(),cycle=acceptedAacCycle(bytes,packets),seconds=2,count=audioPacketCount(seconds);
 const output=Array.from({length:count},(_,i)=>({pts:i*1024,dts:i*1024,data_hash:hash(cycle.frames[i%48].payload)}));
 const proof=checkCopiedAudio(output,cycle,seconds);assert.equal(proof.padding_samples,256);
 output[50].pts++;assert.throws(()=>checkCopiedAudio(output,cycle,seconds));output[50].pts--;
 output[50].data_hash='SHA256:wrong';assert.throws(()=>checkCopiedAudio(output,cycle,seconds));
});
