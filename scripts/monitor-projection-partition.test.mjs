import test from 'node:test';
import assert from 'node:assert/strict';
import {monitorProjectionPartition} from './monitor-projection-partition.mjs';
function fixture(values){
  const raw=Buffer.alloc(48*74*16);
  for(let offset=0;offset<raw.length;offset+=16)values.forEach((v,i)=>raw.writeFloatLE(v,offset+4*i));
  return raw;
}
test('valid four-channel probe remains byte exact',()=>{
  const raw=fixture([.125,.25,.5,.125]);
  const result=monitorProjectionPartition(raw);
  assert.equal(result.method,'four-measured-channels');assert.deepEqual(result.bytes,raw);
});
test('opaque-alpha probe recovers fourth weight without altering measured RGB or original',()=>{
  const raw=fixture([.125,.25,.5,1]),before=Buffer.from(raw);
  const result=monitorProjectionPartition(raw);
  assert.equal(result.method,'bilinear-partition-of-unity-fourth-weight');
  assert.deepEqual(result.bytes,fixture([.125,.25,.5,.125]));assert.deepEqual(raw,before);
});
test('invalid negative, nonfinite, over-one or impossible partitions refuse',()=>{
  for(const values of [[-.1,0,0,1],[NaN,0,0,1],[Infinity,0,0,1],[1.1,0,0,1],
    [.5,.5,.5,1],[.1,.1,.1,.1],[.2,.2,.2,.9]])assert.throws(()=>monitorProjectionPartition(fixture(values)));
});
test('wrong shape and non-buffer refuse',()=>{
  assert.throws(()=>monitorProjectionPartition(Buffer.alloc(16)));
  assert.throws(()=>monitorProjectionPartition(new Uint8Array(48*74*16)));
});
