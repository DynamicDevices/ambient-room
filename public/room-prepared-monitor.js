// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Original prepared artwork only; this module reads no canvas or external URL.
import * as THREE from 'three';
import {monitorMipBytes} from './room-monitor-mips.js';

export function preparedMonitorTexture(rgba,{mipMode='gpu'}={}){
  if(!(rgba instanceof Uint8Array)||rgba.length!==640*360*4||!['gpu','canonical'].includes(mipMode))throw new TypeError('Exact prepared RGBA monitor pixels and known mip mode required');
  for(let i=3;i<rgba.length;i+=4)if(rgba[i]!==255)throw new TypeError('Opaque prepared artwork required');
  const flip=({data,width,height})=>{
    const output=new Uint8Array(data.length),stride=width*4;
    for(let y=0;y<height;y++)output.set(data.subarray(y*stride,(y+1)*stride),(height-1-y)*stride);
    return {data:output,width,height};
  };
  const levels=mipMode==='canonical'?monitorMipBytes(rgba,640,360).map(flip):[flip({data:rgba,width:640,height:360})];
  const first=levels[0],texture=new THREE.DataTexture(first.data,first.width,first.height,THREE.RGBAFormat,THREE.UnsignedByteType);
  texture.colorSpace=THREE.SRGBColorSpace;texture.flipY=false;
  texture.minFilter=THREE.LinearMipmapLinearFilter;texture.magFilter=THREE.LinearFilter;
  texture.generateMipmaps=mipMode==='gpu';
  if(mipMode==='canonical')texture.mipmaps=levels;
  texture.needsUpdate=true;return texture;
}
