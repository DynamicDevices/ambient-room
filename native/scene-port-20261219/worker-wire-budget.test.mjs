// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only; no worker, GPU, source observer or networking.
import assert from 'node:assert/strict';
import test from 'node:test';
import {WorkerWireBudget,signedEncodedVideoLimit} from './worker-wire-budget.mjs';
import {ROOM_MAX_SNAPSHOT_BYTES} from '../../public/room-contract.js';
const packet=(kind,payload=Buffer.alloc(0),sequence=0)=>{
 const header=Buffer.from(JSON.stringify({schema:1,kind,...(kind==='encoded'?{video:{sequence}}:{})}));
 const prefix=Buffer.alloc(8);prefix.writeUInt32BE(header.length);prefix.writeUInt32BE(payload.length,4);
 return Buffer.concat([prefix,header,payload]);
};
const controls=()=>[packet('worker_ready'),packet('begun')];
test('worker uses the signed qualification cap, not an absent renderer-media field',()=>{
 const grant={resources:{qualification:{cumulative_encoded_video_bytes_max:450000000},native_renderer:{media:{}}}};
 const bytes=signedEncodedVideoLimit(grant);
 assert.equal(bytes,450000000);
 assert.equal(new WorkerWireBudget(12000,bytes).videoBytes,450000000);
 // A renderer-media value is not a substitute for the signed qualification cap.
 for(const value of [undefined,null,0,-1,1.5,Infinity,'450000000',Number.MAX_SAFE_INTEGER+1]){
  const invalid={resources:{qualification:{cumulative_encoded_video_bytes_max:value},native_renderer:{media:{cumulative_encoded_video_bytes_max:450000000}}}};
  assert.throws(()=>signedEncodedVideoLimit(invalid),/Signed qualification/);
 }
 assert.throws(()=>signedEncodedVideoLimit({resources:{}}),/Signed qualification/);
});
test('raw cap excludes bounded framing with fragmented and coalesced packets',()=>{
 const data=Buffer.concat([...controls(),packet('encoded',Buffer.alloc(7)),packet('encoded',Buffer.alloc(3),1),packet('worker_complete')]);
 for(const size of [1,3,8,31,data.length]){
  const budget=new WorkerWireBudget(2,10);
  for(let i=0;i<data.length;i+=size)budget.push(data.subarray(i,i+size));
  budget.finish();assert.equal(budget.rawBytes,10);assert.equal(budget.wireBytes,data.length);assert(data.length>budget.videoBytes);
 }
});
test('raw payload exceeding signed cap is refused independently of wire allowance',()=>{
 const budget=new WorkerWireBudget(1,10);budget.push(Buffer.concat(controls()));
 assert.throws(()=>budget.push(packet('encoded',Buffer.alloc(11))),/Signed raw video cap/);
});
test('oversized headers and payloads, duplicate controls and wrong order are refused',()=>{
 const header=Buffer.alloc(8);header.writeUInt32BE(ROOM_MAX_SNAPSHOT_BYTES+1);
 assert.throws(()=>new WorkerWireBudget(1,10).push(header));
 header.writeUInt32BE(10);header.writeUInt32BE(16777217,4);
 assert.throws(()=>new WorkerWireBudget(1,10).push(header));
 for(const packets of [[packet('begun')],[packet('worker_ready'),packet('worker_ready')],
  [...controls(),packet('worker_complete')],[...controls(),packet('encoded',Buffer.alloc(1),1)]]){
  assert.throws(()=>new WorkerWireBudget(1,10).push(Buffer.concat(packets)));
 }
});
test('completion requires all payload bytes, all frames and the final control',()=>{
 const complete=Buffer.concat([...controls(),packet('encoded',Buffer.alloc(10)),packet('worker_complete')]);
 for(const n of [1,7,complete.length-1,Buffer.concat([...controls(),packet('encoded',Buffer.alloc(10))]).length]){
  const budget=new WorkerWireBudget(1,10);budget.push(complete.subarray(0,n));assert.throws(()=>budget.finish());
 }
 assert.throws(()=>new WorkerWireBudget(0,10));assert.throws(()=>new WorkerWireBudget(1,Infinity));
});
