// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {preparedMonitorTexture} from '../public/room-prepared-monitor.js';

const pixels=()=>{
  const rgba=new Uint8Array(640*360*4).fill(255);
  rgba.fill(0,0,640*4);for(let i=3;i<640*4;i+=4)rgba[i]=255;
  return rgba;
};

test('prepared source uses owned vertically oriented bytes with explicit GPU mip filtering',()=>{
  const rgba=pixels(),texture=preparedMonitorTexture(rgba);
  try{
    assert.equal(texture.colorSpace,THREE.SRGBColorSpace);assert.equal(texture.flipY,false);
    assert.equal(texture.minFilter,THREE.LinearMipmapLinearFilter);assert.equal(texture.generateMipmaps,true);
    assert.equal(texture.image.data[0],255);assert.equal(texture.image.data[640*359*4],0);
    rgba.fill(33);assert.equal(texture.image.data[0],255);assert.equal(texture.image.data[640*359*4],0);
  }finally{texture.dispose();}
});

test('canonical prepared texture uses explicit complete mip bytes rather than canvas readback',()=>{
  const texture=preparedMonitorTexture(pixels(),{mipMode:'canonical'});
  try{
    assert.equal(texture.generateMipmaps,false);
    assert.deepEqual(texture.mipmaps.map(level=>[level.width,level.height]),
      [[640,360],[320,180],[160,90],[80,45],[40,22],[20,11],[10,5],[5,2],[2,1],[1,1]]);
    assert.equal(texture.mipmaps[0].data,texture.image.data);
    assert.equal(texture.mipmaps.at(-1).data.length,4);
  }finally{texture.dispose();}
});

test('reject nonopaque, incorrectly sized and unknown-mode prepared inputs',()=>{
  for(const [rgba,options]of [[new Uint8Array(640*360*4),{}],[new Uint8Array(4),{}],
    [pixels(),{mipMode:'fit-screenshot'}],[new Float32Array(640*360*4),{}]])assert.throws(()=>preparedMonitorTexture(rgba,options));
});
