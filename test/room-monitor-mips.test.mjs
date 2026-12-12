// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {monitorMipBytes} from '../public/room-monitor-mips.js';

test('canonical mip chain keeps independent input and reaches opaque1x1 through odd dimensions',()=>{
  const rgba=new Uint8Array(5*3*4).fill(255);
  const chain=monitorMipBytes(rgba,5,3);
  assert.deepEqual(chain.map(({width,height})=>[width,height]),[[5,3],[2,1],[1,1]]);
  rgba.fill(0);assert.ok(chain.every(level=>level.data.every(byte=>byte===255)));
});

test('mip generation averages linear light, not encoded byte colours',()=>{
  const rgba=Uint8Array.from([0,0,0,255,255,255,255,255,0,0,0,255,255,255,255,255]);
  assert.deepEqual([...monitorMipBytes(rgba,2,2)[1].data],[188,188,188,255]);
});

test('reject invalid extent, alpha, type and excess artwork without clipping',()=>{
  for(const [data,width,height]of [[new Uint8Array(4),1,1],[new Float32Array(4),1,1],
    [new Uint8Array(4).fill(255),2,1],[new Uint8Array(4).fill(255),0,1],
    [new Uint8Array(4).fill(255),641,1]])assert.throws(()=>monitorMipBytes(data,width,height));
});
