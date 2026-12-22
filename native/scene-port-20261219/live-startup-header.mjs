// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
// Codec configuration only: never a frame, observation or media acknowledgement.
export function startupHeader(line){
 assert.match(line,/^PORT_SCENE_CODEC_HEADER (?:[a-f0-9]{2}){1,4096}$/);
 const bytes=Buffer.from(line.slice('PORT_SCENE_CODEC_HEADER '.length),'hex');
 // Validate using byte offsets rather than hex matches, which can be unaligned.
 const types=[];let offset=0;
 while(offset<bytes.length){
  const n=bytes.subarray(offset,offset+4).equals(Buffer.from([0,0,0,1]))?4:bytes.subarray(offset,offset+3).equals(Buffer.from([0,0,1]))?3:0;
  assert(n&&offset+n<bytes.length,'AnnexB codec header required');
  assert.equal(bytes[offset+n]&0x80,0,'NAL forbidden-zero bit');
  const type=bytes[offset+n]&31;assert(type===7||type===8,'Only SPS/PPS, never media');types.push(type);
  offset+=n+1;while(offset<bytes.length&&!bytes.subarray(offset,offset+3).equals(Buffer.from([0,0,1]))&&!bytes.subarray(offset,offset+4).equals(Buffer.from([0,0,0,1])))offset++;
 }
 assert(types.length===2&&types.filter(t=>t===7).length===1&&types.filter(t=>t===8).length===1,'Exactly one SPS and one PPS required');return bytes;
}
