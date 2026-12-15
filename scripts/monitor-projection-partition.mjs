// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';

// Old frozen bundles force the measured fourth weight to opaque alpha. Keep
// the three measured RGB weights and recover the fourth by partition of unity.
// Never fit to an image, clip invalid data, or relax independent reference tests.
export function monitorProjectionPartition(raw){
  assert.ok(Buffer.isBuffer(raw)&&raw.length===48*74*4*4,'Exact projection probe required');
  const bytes=Buffer.from(raw);let opaque=true;
  for(let offset=0;offset<raw.length;offset+=16){
    const values=Array.from({length:4},(_,i)=>raw.readFloatLE(offset+i*4));
    assert.ok(values.every(value=>Number.isFinite(value)&&value>=0&&value<=1),'Finite bounded weights required');
    opaque&&=values[3]===1;
  }
  if(opaque){
    for(let offset=0;offset<bytes.length;offset+=16){
      // Match float32 addition used by the independent Python recovery.
      const sum=Math.fround(Math.fround(raw.readFloatLE(offset)+raw.readFloatLE(offset+4))+raw.readFloatLE(offset+8));
      assert.ok(sum>=0&&sum<=1,'Invalid RGB partition; no clipping');
      bytes.writeFloatLE(Math.fround(1-sum),offset+12);
    }
  }
  for(let offset=0;offset<bytes.length;offset+=16){
    const sum=Array.from({length:4},(_,i)=>bytes.readFloatLE(offset+i*4)).reduce((a,b)=>a+b,0);
    assert.ok(Math.abs(sum-1)<=4*2**-23,'Projection partition must sum to one');
  }
  return {bytes,method:opaque?'bilinear-partition-of-unity-fourth-weight':'four-measured-channels'};
}
