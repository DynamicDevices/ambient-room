// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {ROOM_MAX_SNAPSHOT_BYTES} from '../../public/room-contract.js';
import {MAX_ENCODED_BYTES} from '../../scripts/browser-room-transport.mjs';
export function signedEncodedVideoLimit(grant){
 const bytes=grant.resources?.qualification?.cumulative_encoded_video_bytes_max;
 assert(Number.isSafeInteger(bytes)&&bytes>0,'Signed qualification cumulative encoded-video limit required');
 return bytes;
}
// Count payload and framing independently without buffering video or creating
// another frame queue. The original signed encoded-video cap is unchanged.
export class WorkerWireBudget{
 constructor(frames,videoBytes){assert(Number.isSafeInteger(frames)&&frames>0);assert(Number.isSafeInteger(videoBytes)&&videoBytes>0);this.frames=frames;this.videoBytes=videoBytes;this.maximumWireBytes=videoBytes+(frames+3)*(8+ROOM_MAX_SNAPSHOT_BYTES);assert(Number.isSafeInteger(this.maximumWireBytes));this.wireBytes=0;this.rawBytes=0;this.encoded=0;this.prefix=Buffer.alloc(8);this.used=0;this.header=null;this.headerUsed=0;this.payloadRemaining=0;this.controls=new Set();}
 push(bytes){
  assert(Buffer.isBuffer(bytes));this.wireBytes+=bytes.length;assert(this.wireBytes<=this.maximumWireBytes,'Bounded wire metadata');
  let at=0;
  while(at<bytes.length){
   if(this.payloadRemaining){const n=Math.min(this.payloadRemaining,bytes.length-at);this.payloadRemaining-=n;at+=n;continue;}
   if(this.used<8){const n=Math.min(8-this.used,bytes.length-at);bytes.copy(this.prefix,this.used,at,at+n);this.used+=n;at+=n;if(this.used<8)continue;
    const h=this.prefix.readUInt32BE(0),p=this.prefix.readUInt32BE(4);assert(h>0&&h<=ROOM_MAX_SNAPSHOT_BYTES&&p<=MAX_ENCODED_BYTES);this.header=Buffer.alloc(h);this.headerUsed=0;}
   const n=Math.min(this.header.length-this.headerUsed,bytes.length-at);bytes.copy(this.header,this.headerUsed,at,at+n);this.headerUsed+=n;at+=n;if(this.headerUsed<this.header.length)continue;
   const h=JSON.parse(this.header.toString('utf8')),p=this.prefix.readUInt32BE(4);assert(h.schema===1);
   if(h.kind==='encoded'){assert(this.controls.has('begun')&&!this.controls.has('worker_complete'));assert(p>0&&h.video?.sequence===this.encoded&&this.encoded<this.frames);this.rawBytes+=p;assert(this.rawBytes<=this.videoBytes,'Signed raw video cap');this.encoded++;}
   else{assert(p===0&&['worker_ready','begun','worker_complete'].includes(h.kind)&&!this.controls.has(h.kind));const expected=this.controls.size===0?'worker_ready':this.controls.size===1?'begun':'worker_complete';assert.equal(h.kind,expected);if(h.kind==='worker_complete')assert.equal(this.encoded,this.frames);this.controls.add(h.kind);}
   this.payloadRemaining=p;this.used=0;this.header=null;
  }
 }
 finish(){assert(this.payloadRemaining===0&&this.used===0&&this.header===null);assert(this.encoded===this.frames&&this.controls.size===3);}
}
