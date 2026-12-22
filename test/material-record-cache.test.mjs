// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import test from 'node:test';
import assert from 'node:assert/strict';
import {MaterialRecordCache} from '../native/scene-port-20261219/material-record-cache.mjs';

function original(id,visible,values){
 const header=Buffer.alloc(8),body=Buffer.alloc(28);
 header.writeUInt32LE(id,0);header.writeUInt32LE(visible?1:0,4);
 values.forEach((v,i)=>body.writeFloatLE(v,i*4));
 return Buffer.concat([header,body]);
}
test('unchanged material inputs reuse their exact original wire record',()=>{
 const cache=new MaterialRecordCache(),values=[.1,.2,.3,0,0,0,1];
 const first=cache.record(42,true,values);
 assert.deepEqual(first,original(42,true,values));
 assert.equal(cache.record(42,true,values.slice()),first);
 assert.deepEqual(cache.record(43,true,values),original(43,true,values));
});
test('each colour, emissive, opacity and visibility change retains original bytes',()=>{
 const cache=new MaterialRecordCache(),values=[.1,.2,.3,0,0,0,1];
 for(let i=0;i<7;i++){
  const before=cache.record(0,true,values),changed=values.slice();changed[i]+=.01;
  const after=cache.record(0,true,changed);
  assert.notEqual(after,before);assert.deepEqual(after,original(0,true,changed));
 }
 assert.deepEqual(cache.record(0,false,values),original(0,false,values));
});
test('cache owns input values and preserves signed zero and float32 rounding',()=>{
 const cache=new MaterialRecordCache(),values=[0,0,0,0,0,0,1];
 const first=cache.record(1,true,values);values[0]=-0;
 assert.deepEqual(cache.record(1,true,values),original(1,true,values));
 assert.notDeepEqual(cache.record(1,true,values),first);
 values[0]=1+Number.EPSILON;
 assert.deepEqual(cache.record(1,true,values),original(1,true,values));
 values[0]=1;
 assert.deepEqual(cache.record(1,true,values),original(1,true,values));
});
test('cached records never mask malformed or nonfinite material inputs',()=>{
 const cache=new MaterialRecordCache(),values=[0,0,0,0,0,0,1];cache.record(0,true,values);
 for(const bad of [NaN,Infinity,-Infinity])assert.throws(()=>cache.record(0,true,[bad,...values.slice(1)]));
 assert.throws(()=>cache.record(0,true,values.slice(1)));
});
