// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Reuse only byte-identical material inputs; no frame or scene-state caching.
import assert from 'node:assert/strict';

export class MaterialRecordCache {
 #rows=new Map();
 record(id,visible,values){
  assert(Number.isSafeInteger(id)&&id>=0&&id<=0xffffffff);
  assert(Array.isArray(values)&&values.length===7&&values.every(Number.isFinite));
  const flag=visible?1:0,previous=this.#rows.get(id);
  if(previous&&previous.flag===flag&&values.every((v,i)=>Object.is(v,previous.values[i])))return previous.bytes;
  const bytes=Buffer.alloc(36);
  bytes.writeUInt32LE(id,0);bytes.writeUInt32LE(flag,4);
  values.forEach((v,i)=>bytes.writeFloatLE(v,8+i*4));
  this.#rows.set(id,{flag,values:values.slice(),bytes});
  return bytes;
 }
}
