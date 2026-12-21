// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Original scene-graph lights; no invented state, graphics or network access.
import assert from 'node:assert/strict';
export function sceneLights(scene,ids){
 const lights=[];
 scene.traverse(light=>{
  if(!light.isLight)return;
  const type=light.isPointLight?1:light.isDirectionalLight?2:light.isHemisphereLight?3:0;
  assert(type,'Native implementation required for '+light.type);
  const p=light.matrixWorld.elements,position=p.slice(12,15),target=[0,0,0];
  if(light.target){light.target.updateMatrixWorld(true);target.splice(0,3,...light.target.matrixWorld.elements.slice(12,15));}
  let visible=true;for(let n=light;n;n=n.parent)visible&&=n.visible;
  const s=light.shadow,c=s?.camera;
  const values=[...light.color.toArray(),visible?light.intensity:0,...position,...target,
   ...(light.groundColor?.toArray()??[0,0,0]),light.distance??0,light.decay??0,
   c?.near??.5,type===1?(light.distance||c?.far||500):(c?.far??500),
   c?.left??-5,c?.right??5,c?.top??5,c?.bottom??-5,s?.normalBias??0,s?.bias??0,s?.radius??1,s?.intensity??1];
  assert(values.length===25&&values.every(Number.isFinite));
  lights.push({type,node:ids.get(light),cast:!!light.castShadow,values,width:s?.mapSize.x??0,height:s?.mapSize.y??0});
 });
 assert(lights.length>0&&lights.length<=16);return lights;
}
export function lightBytes(lights,exposure,shadowDirty){
 assert(Number.isFinite(exposure)&&exposure>0&&exposure<=10);
 const b=Buffer.alloc(12+lights.length*120);b.writeFloatLE(exposure);b.writeUInt32LE(shadowDirty?1:0,4);b.writeUInt32LE(lights.length,8);
 lights.forEach((l,i)=>{const at=12+i*120;b.writeUInt32LE(l.type,at);b.writeUInt32LE(l.node,at+4);b.writeUInt32LE(l.cast?1:0,at+8);l.values.forEach((v,j)=>b.writeFloatLE(v,at+12+j*4));b.writeUInt32LE(l.width,at+112);b.writeUInt32LE(l.height,at+116);});return b;
}
