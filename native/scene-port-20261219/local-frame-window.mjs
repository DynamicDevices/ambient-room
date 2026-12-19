// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Two TOTAL submitted frames overlap translation/encoding/local admission.
// This tightens the signed four-total maximum; only a genuine ACK frees a slot.
import assert from 'node:assert/strict';
export async function localFrameWindow({total,submit,onAccepted}){
 assert(Number.isSafeInteger(total)&&total>0&&total<=12000);
 const queue=[];let next=0,accepted=0;
 const fill=()=>{while(next<total&&queue.length<2){const index=next++,promise=Promise.resolve().then(()=>submit(index));promise.catch(()=>{});queue.push({index,promise});}};
 fill();
 while(queue.length){
  const entry=queue[0];assert.equal(entry.index,accepted);
  const frame=await entry.promise;assert(frame.local_ack,'Actual receiver/writer ACK required');
  assert.equal(frame.local_ack.sequence,entry.index);
  await onAccepted(frame,entry.index); // includes the worker's exact ACK handoff
  queue.shift();accepted++;fill();
 }
 assert.equal(accepted,total);
}
