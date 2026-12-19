// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {localFrameWindow} from './local-frame-window.mjs';
test('translation/encoding overlap, at most two TOTAL through ordered genuine ACK',async()=>{
 const submitted=[],accepted=[],pending=new Map();let release,atAck;
 const blocked=new Promise(r=>release=r),ackReached=new Promise(r=>atAck=r);
 const run=localFrameWindow({total:6,submit:index=>{submitted.push(index);return new Promise(r=>pending.set(index,r));},onAccepted:async(frame,index)=>{accepted.push(index);if(index===0){atAck();await blocked;}}});
 await Promise.resolve();assert.deepEqual(submitted,[0,1]);
 pending.get(1)({local_ack:{sequence:1}});pending.get(0)({local_ack:{sequence:0}});await ackReached;
 assert.deepEqual(submitted,[0,1]);assert.deepEqual(accepted,[0]);release();
 for(let index=2;index<6;index++){while(!pending.has(index))await new Promise(r=>setImmediate(r));assert(submitted.length-accepted.length<=2);pending.get(index)({local_ack:{sequence:index}});}
 await run;assert.deepEqual(accepted,[0,1,2,3,4,5]);
});
test('encoding alone or a fabricated/reordered ACK never frees a slot',async()=>{
 await assert.rejects(localFrameWindow({total:3,submit:async()=>({}),onAccepted:async()=>assert.fail()}),/receiver/);
 await assert.rejects(localFrameWindow({total:3,submit:async()=>({local_ack:{sequence:99}}),onAccepted:async()=>assert.fail()}));
});
