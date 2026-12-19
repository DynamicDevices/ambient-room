// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live.
// Offline ASSET translation, not a renderer or browser emulator. No GPU/network.
import assert from 'node:assert/strict';
import {readFile,writeFile,mkdtemp} from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import {hostname,userInfo} from 'node:os';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {cleanRugPart,averageRugColour} from './clean-rug.mjs';
import {loadTextureFont,rasterTexture} from './texture-raster.mjs';
const root='/home/ajlennon/.codex/visualizations/2026/12/09/01a25839-c14a-7172-95fe-b57f8b25fdb4';
const archive='/data_drive/dd/personal/ambient-room/artifacts/review-ten-minute-sender-20261218/artifacts/ten-minute-review-602-nuXtne';
const proposal='/home/ajlennon/.cursor/config/action-proposals/ambient-room-native-20fps-20261219.json';
const digest='f7977ec8dbe327c70766c0acb035555a62258ed75774c6f09191147a42d4744e';
const sha=x=>createHash('sha256').update(x).digest('hex');
const v=spawnSync('/home/ajlennon/.agents/skills/ops-security/scripts/action-approval-gui',['--verify',proposal],{encoding:'utf8',timeout:20000,maxBuffer:4096});assert.equal(v.status,0);assert(v.stdout.includes('VERIFIED_PROPOSAL_SHA256='+digest));
assert.equal(hostname(),'Framework');assert.equal(userInfo().username,'ajlennon');assert.equal(process.getuid(),1000);
const grant=JSON.parse(await readFile(proposal));assert(Date.now()+180000<Date.parse(grant.authority.expires_at));
async function bound(x){if(x&&typeof x==='object'){if(x.path&&x.sha256)assert.equal(sha(await readFile(x.path)),x.sha256,x.path);for(const v of Object.values(x))await bound(v);}}await bound(grant);
const out=await mkdtemp(root+'/native-scene-export-'),sources={};
const receipt={schema:1,output:out,grant:digest,script_sha256:sha(await readFile(import.meta.filename)),clean_rug_sha256:sha(await readFile(new URL('./clean-rug.mjs',import.meta.url))),asset_translation_only:true,gpu_execution:false,browser_execution:false,visual_acceptance:false,complete:false};
await writeFile(out+'/started.json',JSON.stringify(receipt)+'\n',{flag:'wx',mode:0o600});
// Record procedural 2D texture instructions for an explicit native texture port.
// Never invent blank pixels for readback or pretend that these are raster assets.
const canvases=[];
class AssetCanvas{
 constructor(){this.width=300;this.height=150;this.style={};this.commands=[];this.id=canvases.length;canvases.push(this);}
 addEventListener(){} removeEventListener(){}
 getContext(kind){assert.equal(kind,'2d','Offline asset extraction must not create a graphics context');return this.context??=new Proxy({canvas:this}, {
  get:(target,key)=>{
   if(key in target)return target[key];
   if(key==='measureText')return text=>{throw Error('Native font metrics required before translating measureText('+JSON.stringify(text)+')');};
   if(['getImageData','putImageData','createImageData','getTransform','isPointInPath'].includes(key))return ()=>{throw Error('Native texture implementation required: '+key);};
   if(key==='createLinearGradient'||key==='createRadialGradient')return (...args)=>{const gradient={kind:key,args,stops:[]};gradient.addColorStop=(at,color)=>gradient.stops.push([at,color]);return gradient;};
   return (...args)=>{this.commands.push({op:String(key),args:args.map(x=>x instanceof AssetCanvas?{canvas:x.id}:x)});};
  },
  set:(target,key,value)=>{target[key]=value;this.commands.push({set:String(key),value});return true;}
 });}
}
const element=()=>({value:'off',checked:false,hidden:false,textContent:'',style:{},dataset:{},classList:{add(){},remove(){},toggle(){}},addEventListener(){},removeEventListener(){},setAttribute(){},getAttribute(){return null;},getBoundingClientRect(){return {width:1920,height:1080};}});
const elements=new Map();const canvas=new AssetCanvas();
globalThis.document={hidden:false,body:element(),documentElement:element(),querySelector(selector){if(selector==='meta[name="ambient-live"]')return null;if(selector==='#room')return canvas;if(!elements.has(selector))elements.set(selector,element());return elements.get(selector);},querySelectorAll(){return [];},createElement(tag){assert.equal(tag,'canvas','Unexpected offline DOM asset: '+tag);return new AssetCanvas();},addEventListener(){}};
globalThis.window=globalThis;globalThis.location={search:'?capture=room',hostname:'127.0.0.1',protocol:'http:',port:''};globalThis.devicePixelRatio=1;
globalThis.addEventListener=()=>{};globalThis.removeEventListener=()=>{};
globalThis.ResizeObserver=class{observe(){} disconnect(){}};
globalThis.requestAnimationFrame=()=>{throw Error('Offline asset extraction must not start an animation loop');};
globalThis.__nativeAssetRenderer={domElement:canvas,shadowMap:{},capabilities:{getMaxAnisotropy:()=>1},setPixelRatio(){},setSize(){},setRenderTarget(){},setClearColor(){},clear(){},dispose(){},render(){throw Error('Offline asset extraction must not render');},getContext(){throw Error('Offline asset extraction must not create WebGL');}};
try{
 const {build}=createRequire(archive+'/package.json')('esbuild');
 const original=await build({absWorkingDir:archive,entryPoints:['public/room3d.js'],bundle:true,format:'iife',platform:'browser',write:false,logLevel:'silent',legalComments:'inline'});
 assert.equal(sha(original.outputFiles[0].contents),'9550960b77d827514fb4b35786615b694b0d1674566857513baef126ea67fa86');
 const built=await build({absWorkingDir:archive,entryPoints:['public/room3d.js'],bundle:true,format:'esm',platform:'node',write:false,logLevel:'silent',legalComments:'inline',plugins:[{name:'native-asset-translation',setup(build){
  build.onLoad({filter:/OrbitControls\.js$/},args=>({contents:'export class OrbitControls {constructor(camera,canvas){this.target={set(){}};} update(){} dispose(){}}',loader:'js'}));
  build.onLoad({filter:/room-panorama\.js$/},args=>({contents:'export function makePanorama(renderer,scene,profile){globalThis.__nativeAssetScene=scene;globalThis.__nativeAssetProfile=profile;return {render(){return null;},dispose(){}};}',loader:'js'}));
  build.onLoad({filter:/\.js$/},async args=>{let source=await readFile(args.path,'utf8');sources[args.path]=sha(source);
   if(args.path===archive+'/public/room3d.js'){
    const marker='new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false })';assert.equal(source.split(marker).length,2);source=source.replace(marker,'globalThis.__nativeAssetRenderer');
   }
   return {contents:source,loader:'js'};
  });
 }}]});
 receipt.translation_bundle_sha256=sha(built.outputFiles[0].contents);
 await import('data:text/javascript;base64,'+Buffer.from(built.outputFiles[0].contents).toString('base64'));
 const scene=globalThis.__nativeAssetScene;assert(scene?.isScene,'Accepted scene construction required');scene.updateMatrixWorld(true);
 const geometries=new Map(),materials=new Map(),nodes=[];
 scene.traverse(object=>{
  const node={id:object.uuid,name:object.name,type:object.type,parent:object.parent?.uuid??null,matrix:object.matrix.toArray(),visible:object.visible,castShadow:object.castShadow,receiveShadow:object.receiveShadow};
  if(object.isInstancedMesh)node.instances={count:object.count,matrix:Array.from(object.instanceMatrix.array),color:object.instanceColor?Array.from(object.instanceColor.array):null};
  if(object.isLight)node.light={color:object.color.toArray(),intensity:object.intensity,distance:object.distance,decay:object.decay,angle:object.angle,penumbra:object.penumbra,groundColor:object.groundColor?.toArray(),target:object.target?.uuid};
  if(object.geometry){const g=object.geometry;node.geometry=g.uuid;if(!geometries.has(g.uuid))geometries.set(g.uuid,{id:g.uuid,groups:g.groups,index:g.index?Array.from(g.index.array):null,attributes:Object.fromEntries(Object.entries(g.attributes).map(([name,a])=>[name,{itemSize:a.itemSize,normalized:a.normalized,array:Array.from(a.array)}]))});}
  if(object.material){const list=Array.isArray(object.material)?object.material:[object.material];node.materials=list.map(m=>m.uuid);for(const m of list)if(!materials.has(m.uuid)){
   const entry={id:m.uuid,type:m.type};
   for(const key of ['color','emissive','roughness','metalness','emissiveIntensity','opacity','transparent','side','depthTest','depthWrite','toneMapped','alphaTest','vertexColors','wireframe'])if(m[key]!==undefined)entry[key]=m[key]?.toArray?m[key].toArray():m[key];
   for(const [key,value]of Object.entries(m))if(value?.isTexture){
    const image=value.image;let source;
    if(image instanceof AssetCanvas)source={canvas:image.id};
    else if(image&&ArrayBuffer.isView(image.data)&&Number.isInteger(image.width)&&Number.isInteger(image.height))source={data_type:image.data.constructor.name,width:image.width,height:image.height,data:Buffer.from(image.data.buffer,image.data.byteOffset,image.data.byteLength).toString('base64')};
    else throw Error('Native texture export requires an explicit known source: '+key+' '+Object.keys(image??{}).join(','));
    entry[key]={id:value.uuid,...source,colorSpace:value.colorSpace,flipY:value.flipY,wrapS:value.wrapS,wrapT:value.wrapT,minFilter:value.minFilter,magFilter:value.magFilter,offset:value.offset.toArray(),repeat:value.repeat.toArray(),rotation:value.rotation,center:value.center.toArray()};
   }
   materials.set(m.uuid,entry);
  }}
  nodes.push(node);
 });
 const textures=canvases.map(c=>({id:c.id,width:c.width,height:c.height,commands:c.commands,rasterized:false}));
 const fontAsset=await loadTextureFont();Object.assign(sources,fontAsset.sources);
 sources[new URL('./texture-raster.mjs',import.meta.url).pathname]=sha(await readFile(new URL('./texture-raster.mjs',import.meta.url)));
 const nativeTextures=[],textureIds=new Map();
 function textureId(map){
  if(!map)return 0xffffffff;
  if(textureIds.has(map.uuid))return textureIds.get(map.uuid);
  assert.equal(map.colorSpace,'srgb','Explicit colour-space port required');
  const image=map.image;let pixels;
  if(image instanceof AssetCanvas)pixels=rasterTexture(textures[image.id],fontAsset.font);
  else {assert(image.data instanceof Uint8Array&&image.data.length===image.width*image.height*4,'RGBA8 native texture required');pixels=Buffer.from(image.data);}
  if(map.flipY){const flipped=Buffer.alloc(pixels.length);for(let y=0;y<image.height;y++)pixels.copy(flipped,(image.height-1-y)*image.width*4,y*image.width*4,(y+1)*image.width*4);pixels=flipped;}
  const head=Buffer.alloc(20);[image.width,image.height,map.wrapS,map.wrapT,1].forEach((value,i)=>head.writeUInt32LE(value,4*i));
  const id=nativeTextures.length;textureIds.set(map.uuid,id);nativeTextures.push(Buffer.concat([head,pixels]));return id;
 }
 const asset={schema:1,source_scene_sha256:'9550960b77d827514fb4b35786615b694b0d1674566857513baef126ea67fa86',profile:globalThis.__nativeAssetProfile,background:scene.background?.toArray(),nodes,geometries:[...geometries.values()],materials:[...materials.values()],procedural_textures:textures};
 await writeFile(out+'/scene.json',JSON.stringify(asset)+'\n',{flag:'wx',mode:0o600});
 // Geometry-only native bring-up artifact, explicitly NOT visual acceptance.
 // Keep full material/texture/node data above for the actual fidelity port.
 const draws=[],texturedDraws=[];let totalVertices=0;const cleanRug={omitted_instances:0,smoothed_backings:0,source_graph_unchanged:true};
 scene.traverse(object=>{
  if(!object.isMesh)return;
  for(let parent=object;parent;parent=parent.parent)if(!parent.visible)return;
  const rugPart=cleanRugPart(object);
  if(rugPart==='omit-raised-pile'){assert(object.isInstancedMesh&&object.count===1800);cleanRug.omitted_instances+=object.count;return;}
  assert(!object.isSkinnedMesh,'Explicit native skin port required');
  for(let instanceIndex=0;instanceIndex<(object.isInstancedMesh?object.count:1);instanceIndex++){
  const world=object.matrixWorld.clone();let instanceColor=null;
  if(object.isInstancedMesh){const instance=world.clone().identity();object.getMatrixAt(instanceIndex,instance);world.multiply(instance);if(object.instanceColor){instanceColor=object.material.color.clone();object.getColorAt(instanceIndex,instanceColor);}}
  const g=object.geometry,p=g.getAttribute('position');if(!g.getAttribute('normal'))g.computeVertexNormals();const n=g.getAttribute('normal');
  const matrix=world.elements,normal=world.clone().invert().transpose().elements;
  const count=g.index?g.index.count:p.count;
  const groups=g.groups.length?g.groups:[{start:0,count,materialIndex:0}];
  for(const group of groups){
   const material=Array.isArray(object.material)?object.material[group.materialIndex]:object.material;if(!material.visible)continue;
   const first=Math.max(group.start,g.drawRange.start),last=Math.min(group.start+group.count,g.drawRange.start+g.drawRange.count,count);
   if(first>=last)continue;assert((last-first)%3===0);const data=Buffer.alloc((last-first)*24),texturedData=Buffer.alloc((last-first)*32);let offset=0,textureOffset=0;
   const map=rugPart==='smooth-texture-average'?null:material.map,uv=g.getAttribute('uv');
   if(map){assert(uv,'Textured mesh requires UVs');map.updateMatrix();}
   for(let j=first;j<last;j++){
    const i=g.index?g.index.getX(j):j,x=p.getX(i),y=p.getY(i),z=p.getZ(i),nx=n.getX(i),ny=n.getY(i),nz=n.getZ(i);
    const values=[matrix[0]*x+matrix[4]*y+matrix[8]*z+matrix[12],matrix[1]*x+matrix[5]*y+matrix[9]*z+matrix[13],matrix[2]*x+matrix[6]*y+matrix[10]*z+matrix[14],normal[0]*nx+normal[4]*ny+normal[8]*nz,normal[1]*nx+normal[5]*ny+normal[9]*nz,normal[2]*nx+normal[6]*ny+normal[10]*nz];
    let u=uv?uv.getX(i):0,v=uv?uv.getY(i):0;
    if(map){const e=map.matrix.elements,oldU=u;u=e[0]*u+e[3]*v+e[6];v=e[1]*oldU+e[4]*v+e[7];}
    for(const value of values){assert(Number.isFinite(value));data.writeFloatLE(value,offset);offset+=4;}
    for(const value of [...values,u,v]){assert(Number.isFinite(value));texturedData.writeFloatLE(value,textureOffset);textureOffset+=4;}
   }
   let nativeColor=material.color?.clone();
   if(rugPart==='smooth-texture-average'){
    const rgb=averageRugColour(material.map?.image);
    // DataTexture is sRGB: decode before the native linear-light shader.
    const linear=c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4;
    nativeColor.setRGB(...rgb.map(linear));cleanRug.smoothed_backings++;
   }
   const header=Buffer.alloc(32);header.writeUInt32LE(last-first,0);const color=nativeColor?.multiply(instanceColor??material.color.clone().setRGB(1,1,1)).toArray()??[1,1,1],emissive=material.emissive?.toArray()??[0,0,0];
   [...color,...emissive.map(c=>c*(material.emissiveIntensity??1)),material.opacity??1].forEach((value,i)=>header.writeFloatLE(value,4+i*4));
   const textureHead=Buffer.alloc(40);header.copy(textureHead);textureHead.writeUInt32LE(textureId(map),32);
   if(material.emissiveMap)assert.equal(material.emissiveMap,map,'Separate emissive UV/texture requires an explicit port');
   const flags=(material.toneMapped?1:0)|(material.transparent?2:0)|(material.depthWrite?4:0)|(material.depthTest?8:0)|(material.isMeshBasicMaterial?16:0)|(material.emissiveMap?32:0);
   textureHead.writeUInt32LE(flags,36);texturedDraws.push(textureHead,texturedData);
   draws.push(header,data);totalVertices+=last-first;
  }
  }
 });
 const header=Buffer.alloc(8);header.write('ARG1',0,'ascii');header.writeUInt32LE(draws.length/2,4);
 await writeFile(out+'/geometry-diagnostic.bin',Buffer.concat([header,...draws]),{flag:'wx',mode:0o600});
 const textureHeader=Buffer.alloc(12);textureHeader.write('ART2');textureHeader.writeUInt32LE(texturedDraws.length/2,4);textureHeader.writeUInt32LE(nativeTextures.length,8);
 await writeFile(out+'/textured-diagnostic.bin',Buffer.concat([textureHeader,...nativeTextures,...texturedDraws]),{flag:'wx',mode:0o600});
 receipt.textured_diagnostic={draws:texturedDraws.length/2,textures:nativeTextures.length,vertices:totalVertices,font:'DejaVu Sans installed outlines; native metrics, not browser font equivalence',live_state:false,accepted_fidelity:false};
 assert.equal(cleanRug.omitted_instances,1800);assert.equal(cleanRug.smoothed_backings,6);
 receipt.geometry_diagnostic={draws:draws.length/2,vertices:totalVertices,clean_rug:cleanRug,geometry_only:true,accepted_fidelity:false,missing:['native textures/text','material fidelity','shadows','live-state/animation port','GPU encoder interoperation']};
 Object.assign(receipt,{complete:true,geometry_count:geometries.size,material_count:materials.size,node_count:nodes.length,texture_count:textures.length,native_texture_port_pending:true,sources});
}catch(error){receipt.error=String(error.message).slice(0,2000);receipt.sources=sources;process.exitCode=1;}
finally{await writeFile(out+'/result.json',JSON.stringify(receipt,null,2)+'\n',{flag:'wx',mode:0o600});console.log(JSON.stringify({output:out,complete:receipt.complete,error:receipt.error,nodes:receipt.node_count,geometries:receipt.geometry_count,materials:receipt.material_count,textures:receipt.texture_count,visual_acceptance:false}));}
