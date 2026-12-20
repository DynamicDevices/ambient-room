// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {open} from 'node:fs/promises';
import {constants} from 'node:fs';
// Missing evidence is unknown, not proof that no network attempt happened.
export async function readBroadcastAttempt(out,{digest,unit,eventId}){
 let file;
 try{
  file=await open(out+'/broadcast-attempt.json',constants.O_RDONLY|constants.O_NOFOLLOW);
  const stat=await file.stat();assert(stat.isFile()&&stat.size<=4096&&stat.uid===process.getuid()&&(stat.mode&0o777)===0o600);
  const receipt=JSON.parse(await file.readFile('utf8'));
  assert.equal(receipt.schema,1);assert.equal(receipt.broadcast_attempted,true);
  assert.equal(receipt.proposal_sha256,digest);assert.equal(receipt.unit,unit);assert.equal(receipt.event_id,eventId);
  assert(Number.isSafeInteger(receipt.pid)&&receipt.pid>0);
  return true;
 }catch{return null;}finally{await file?.close();}
}
