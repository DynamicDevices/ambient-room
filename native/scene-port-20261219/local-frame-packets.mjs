// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {MAX_ENCODED_BYTES} from '../../scripts/browser-room-transport.mjs';
import {ROOM_MAX_SNAPSHOT_BYTES} from '../../public/room-contract.js';
export function localVideoPackets(frame){
 assert(Buffer.isBuffer(frame.observationBytes)&&frame.observationBytes.length>0&&frame.observationBytes.length<=ROOM_MAX_SNAPSHOT_BYTES);
 assert(Buffer.isBuffer(frame.payload)&&frame.payload.length>0&&frame.payload.length<=MAX_ENCODED_BYTES);
 return [
  {header:{schema:1,kind:'local_observation',video:frame.header},payload:frame.observationBytes},
  {header:{schema:1,kind:'local_video',video:frame.header,connected:true},payload:frame.payload}
 ];
}
export function localFrameWriter(write){
 let tail=Promise.resolve();
 return frame=>{
  const packets=localVideoPackets(frame);
  // Concurrent frame submissions must never interleave the two wire packets.
  const job=tail.then(async()=>{for(const packet of packets)await write(packet.header,packet.payload);});
  tail=job;job.catch(()=>{});return job;
 };
}
