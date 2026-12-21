// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
export const LINE_SEGMENTS=2048,LINE_STRIP=4096,LINE_LOOP=8192,SPRITE=16384;
export function primitiveFlags(object){
 if(object.isSprite){
  assert.equal(object.material.rotation??0,0,'Rotated sprites need an explicit native port');
  assert(object.material.sizeAttenuation!==false,'Screen-size sprite needs an explicit native port');
  assert.equal(object.center.x,.5);assert.equal(object.center.y,.5);
  return SPRITE;
 }
 if(object.isLine)return object.isLineSegments?LINE_SEGMENTS:object.isLineLoop?LINE_LOOP:LINE_STRIP;
 if(object.isMesh){assert(!object.isSkinnedMesh,'Skinned meshes need an explicit native port');return 0;}
 assert(!object.isPoints&&!object.geometry&&!object.material,'Unsupported renderable scene object: '+object.type);
 return null;
}
export function validPrimitiveCount(flags,count){
 assert(Number.isSafeInteger(count)&&count>0);
 if(flags===LINE_SEGMENTS)assert(count%2===0);
 else if(flags===LINE_STRIP||flags===LINE_LOOP)assert(count>=2);
 else assert(count%3===0);
}
