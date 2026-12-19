// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Match the original guest's 1024-sample padded AAC loop; no re-encoding.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const hash=bytes=>'SHA256:'+createHash('sha256').update(bytes).digest('hex');

export function acceptedAacCycle(adts,packets){
 assert(Buffer.isBuffer(adts)&&adts.length<=4*1024*1024,'Bounded accepted AAC');
 assert(Array.isArray(packets)&&packets.length>0&&packets.length<=5626);
 const frames=[];
 for(let at=0;at<adts.length;){
  assert(at+7<=adts.length&&adts[at]===255&&(adts[at+1]&0xf6)===0xf0,'ADTS header');
  assert(adts[at+1]&1,'CRC ADTS needs explicit support');
  assert.equal((adts[at+2]>>6)+1,2,'AAC LC only');
  assert.equal((adts[at+2]>>2)&15,3,'48kHz only');
  assert.equal(((adts[at+2]&1)<<2)|(adts[at+3]>>6),2,'Stereo only');
  assert.equal(adts[at+6]&3,0,'One AAC block per packet');
  const length=((adts[at+3]&3)<<11)|(adts[at+4]<<3)|(adts[at+5]>>5);
  assert(length>7&&at+length<=adts.length,'ADTS frame extent');
  frames.push({bytes:adts.subarray(at,at+length),payload:adts.subarray(at+7,at+length)});at+=length;
 }
 assert.equal(frames.length,packets.length,'ADTS/source packet count');
 const content=[];let index=0;
 for(let i=0;i<packets.length;i++){
  const packet=packets[i];assert(Number.isSafeInteger(packet.pts)&&packet.pts===packet.dts);
  assert.equal(hash(frames[i].payload),packet.data_hash,'Accepted AAC payload changed');
  assert.equal(frames[i].payload.length,Number(packet.size));
  if(packet.pts<0)continue; // Same negative encoder-preroll rule as guest.
  assert.equal(packet.pts,index++*1024,'Original AAC cadence');
  assert(Number.isInteger(packet.duration)&&packet.duration>0&&packet.duration<=1024);
  content.push(frames[i]);
 }
 assert(content.length>0&&content.length*1024<=120*48000);
 return {frames:content,cycle_samples:content.length*1024,sample_rate:48000,omitted_preroll:packets.length-content.length};
}

export function audioPacketCount(seconds){
 assert(Number.isFinite(seconds)&&seconds>0&&seconds<=600);
 return Math.ceil(seconds*48000/1024);
}

export function checkCopiedAudio(packets,cycle,seconds){
 const count=audioPacketCount(seconds);assert.equal(packets.length,count,'Complete AAC timeline');
 for(let i=0;i<count;i++){
  assert.equal(packets[i].pts,i*1024,'Continuous AAC sample timestamp');
  assert.equal(packets[i].dts,packets[i].pts,'AAC decode order');
  assert.equal(packets[i].data_hash,hash(cycle.frames[i%cycle.frames.length].payload),'Byte-identical repeated AAC');
 }
 return {copied_packets:count,decoded_samples:count*1024,requested_samples:seconds*48000,padding_samples:count*1024-seconds*48000,packet_payload_identity:true};
}
