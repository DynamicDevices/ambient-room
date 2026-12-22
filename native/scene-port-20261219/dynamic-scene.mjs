// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Bounded native draw asset + incremental scene-state messages. No GPU/network.
import assert from 'node:assert/strict';
import {sha} from './guarded-unit.mjs';
import {cleanRugPart,averageRugColour,requireNativeBumpPolicy} from './clean-rug.mjs';
import {rasterTexture} from './texture-raster.mjs';
import {lightBytes} from './scene-lights.mjs';
import {primitiveFlags,validPrimitiveCount,SPRITE} from './scene-primitives.mjs';
import {linearSceneBackground} from './scene-background.mjs';
import {MaterialRecordCache} from './material-record-cache.mjs';
const linear=c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4;
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const floats=values=>{const b=Buffer.alloc(values.length*4);values.forEach((v,i)=>{assert(Number.isFinite(v));b.writeFloatLE(v,i*4);});return b;};

export function dynamicScene(engine,fonts,{cacheNodeTransforms=true,fps=20}={}){
 assert(fps===10||fps===20,'Explicit native frame cadence required');
 const nodes=[];engine.scene.updateMatrixWorld(true);engine.scene.traverse(object=>nodes.push(object));
 assert(nodes.length>0&&nodes.length<=10000);const ids=new Map(nodes.map((n,i)=>[n,i]));
 const textures=[],textureIds=new Map(),draws=[],parts=[];let vertices=0,omitted=0,smoothed=0;
 const paint=(image,commands)=>rasterTexture({width:image.width,height:image.height,commands},fonts.font,{monospace:fonts.monospace});
 function pixels(map,commands=null){
  const image=map.image;let bytes;
  if(Number.isInteger(image.id)&&engine.canvases[image.id]===image)bytes=paint(image,commands??image.commands);
  else{assert(image.data instanceof Uint8Array&&image.data.length===image.width*image.height*4);bytes=Buffer.from(image.data);}
  if(map.flipY){const flipped=Buffer.alloc(bytes.length);for(let y=0;y<image.height;y++)bytes.copy(flipped,(image.height-1-y)*image.width*4,y*image.width*4,(y+1)*image.width*4);bytes=flipped;}
  return bytes;
 }
 function texture(map){
  if(!map)return 0xffffffff;if(textureIds.has(map))return textureIds.get(map);
  assert.equal(map.colorSpace,'srgb');assert(textures.length<64);const image=map.image;
  assert(image.width>0&&image.height>0&&image.width<=1024&&image.height<=1024);
  const bytes=pixels(map),id=textures.length;textureIds.set(map,id);textures.push({map,bytes,hash:sha(bytes),paint_key:JSON.stringify(image.commands??null)});return id;
 }
 function materialValues(draw){
  const m=draw.material,c=draw.rug??m.color?.toArray()??[1,1,1],e=m.emissive?.toArray()??[0,0,0];
  return [...c.map((v,i)=>v*draw.tint[i]),...e.map(v=>v*(m.emissiveIntensity??1)),m.opacity??1];
 }
 const material=draw=>floats(materialValues(draw));
 // Include initially hidden meshes: later state must be able to reveal them.
 for(const object of nodes){
  const primitive=primitiveFlags(object);if(primitive===null)continue;const rug=object.isMesh?cleanRugPart(object):null;
  if(rug==='omit-raised-pile'){assert(object.isInstancedMesh&&object.count===1800);omitted+=object.count;continue;}
  assert(!object.isSkinnedMesh);const g=object.geometry,p=g.getAttribute('position');if(!g.getAttribute('normal')&&primitive===0)g.computeVertexNormals();const n=g.getAttribute('normal'),uv=g.getAttribute('uv'),count=g.index?g.index.count:p.count;
  for(let instance=0;instance<(object.isInstancedMesh?object.count:1);instance++){
   const matrix=object.matrix.clone().identity();let tint=[1,1,1];
   if(object.isInstancedMesh){object.getMatrixAt(instance,matrix);if(object.instanceColor){const color=object.material.color.clone();object.getColorAt(instance,color);tint=color.toArray();}}
   const transform=matrix.elements,normal=matrix.clone().invert().transpose().elements;
   for(const group of g.groups.length?g.groups:[{start:0,count,materialIndex:0}]){
    const m=Array.isArray(object.material)?object.material[group.materialIndex]:object.material;
    requireNativeBumpPolicy(object,m); // No silently discarded authored bump maps.
    const first=Math.max(group.start,g.drawRange.start),last=Math.min(group.start+group.count,g.drawRange.start+g.drawRange.count,count);if(first>=last)continue;
    validPrimitiveCount(primitive,last-first);const map=rug==='smooth-texture-average'?null:m.map;
    if(map){assert(uv);map.updateMatrix();}if(m.emissiveMap&&rug!=='smooth-texture-average')assert.equal(m.emissiveMap,map);
    const draw={node:ids.get(object),object,primitive,material:m,tint,rug:rug==='smooth-texture-average'?averageRugColour(m.map.image).map(linear):null};if(draw.rug)smoothed++;
    const flags=primitive|(m.toneMapped?1:0)|(m.transparent?2:0)|(m.depthWrite?4:0)|(m.depthTest?8:0)|(m.isMeshBasicMaterial||primitive?16:0)|(m.emissiveMap&&map?32:0)|(primitive===0&&object.castShadow?64:0)|(primitive===0&&object.receiveShadow?128:0)|(m.side===2||primitive?256:0)|(m.side===1?512:0)|(!object.frustumCulled||primitive===SPRITE?1024:0);
    const header=Buffer.concat([u32(last-first),material(draw),u32(texture(map)),u32(flags),u32(draw.node),floats([m.roughness??1,m.metalness??0])]),data=Buffer.alloc((last-first)*32);
    for(let j=first;j<last;j++){
     const i=g.index?g.index.getX(j):j,x=p.getX(i),y=p.getY(i),z=p.getZ(i),nx=n?n.getX(i):0,ny=n?n.getY(i):0,nz=n?n.getZ(i):1;let u=uv?uv.getX(i):0,v=uv?uv.getY(i):0;
     if(map){const e=map.matrix.elements,oldU=u;u=e[0]*u+e[3]*v+e[6];v=e[1]*oldU+e[4]*v+e[7];}
     floats([transform[0]*x+transform[4]*y+transform[8]*z+transform[12],transform[1]*x+transform[5]*y+transform[9]*z+transform[13],transform[2]*x+transform[6]*y+transform[10]*z+transform[14],normal[0]*nx+normal[4]*ny+normal[8]*nz,normal[1]*nx+normal[5]*ny+normal[9]*nz,normal[2]*nx+normal[6]*ny+normal[10]*nz,u,v]).copy(data,(j-first)*32);
    }
    parts.push(header,data);draws.push(draw);vertices+=last-first;assert(draws.length<=10000&&vertices<=1000000);
   }
  }
 }
 assert.equal(omitted,1800);assert.equal(smoothed,6);assert(textures.reduce((n,t)=>n+t.bytes.length,0)<=16777216);
 const textureParts=textures.map(t=>Buffer.concat([u32(t.map.image.width),u32(t.map.image.height),u32(t.map.wrapS),u32(t.map.wrapT),u32(1),t.bytes]));
 const asset=Buffer.concat([Buffer.from('ART5'),u32(draws.length),u32(textures.length),u32(nodes.length),floats(linearSceneBackground(engine.scene)),...textureParts,...parts]);
 const previousNodes=new Map(),previousNodeInputs=new Map(),previousMaterials=new Map(),materialRecords=new MaterialRecordCache();let sequence=0,previousShadowKey=null;
 return {asset,counts:{nodes:nodes.length,draws:draws.length,textures:textures.length,vertices,omitted_rug_instances:omitted},
  frame(snapshot,seconds,playback=null){
   assert.equal(seconds,sequence/fps,'Exact native profile frame timeline');
   const state=engine.sample(snapshot,seconds,playback),nodeUpdates=[],materialUpdates=[],textureUpdates=[];
   assert.equal(state.sequence,sequence,'Scene translator/frame sequence mismatch');
   for(const node of state.nodes){
    const previous=previousNodeInputs.get(node.id);
    // Unchanged double-precision transforms produce identical wire bytes and
    // inverse-transposes. Do not allocate/invert every static node at20Hz.
    if(cacheNodeTransforms&&previous&&previous.visible===node.visible&&node.matrix.every((v,i)=>Object.is(v,previous.matrix[i])))continue;
    previousNodeInputs.set(node.id,{visible:node.visible,matrix:node.matrix.slice()});
    const object=nodes[node.id],record=Buffer.concat([u32(node.id),u32(node.visible?1:0),floats(node.matrix),floats(object.matrixWorld.clone().invert().transpose().toArray())]);
    if(!previousNodes.get(node.id)?.equals(record)){nodeUpdates.push(record);previousNodes.set(node.id,record);}
   }
   for(let id=0;id<draws.length;id++){const draw=draws[id];assert.equal(primitiveFlags(draw.object),draw.primitive);const record=materialRecords.record(id,draw.material.visible,materialValues(draw));
    if(!previousMaterials.get(id)?.equals(record)){materialUpdates.push(record);previousMaterials.set(id,record);}
   }
   const paints=new Map(state.textures.map(t=>[t.id,t.commands]));
   for(let id=0;id<textures.length;id++){
    const t=textures[id],commands=paints.get(t.map.image.id);if(!commands)continue;const key=JSON.stringify(commands);if(key===t.paint_key)continue;
    const bytes=pixels(t.map,commands),hash=sha(bytes);t.paint_key=key;if(hash===t.hash)continue;t.hash=hash;
    textureUpdates.push(Buffer.concat([u32(id),u32(t.map.image.width),u32(t.map.image.height),bytes]));
   }
   const header=Buffer.alloc(28);header.write('ARF2');header.writeUInt32LE(sequence,4);header.writeDoubleLE(seconds,8);header.writeUInt32LE(nodeUpdates.length,16);header.writeUInt32LE(materialUpdates.length,20);header.writeUInt32LE(textureUpdates.length,24);
   const lighting=lightBytes(state.lights,state.exposure,previousShadowKey!==state.shadow_key);previousShadowKey=state.shadow_key;
   const message=Buffer.concat([header,...nodeUpdates,...materialUpdates,...textureUpdates,lighting]);assert(message.length+4<=16777216);
   sequence++;return Buffer.concat([u32(message.length),message]);
  },
 };
}
