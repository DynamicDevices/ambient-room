// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk.
// Original scene construction/state math ONLY. No browser, pixels or network.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {sha,verify} from './guarded-unit.mjs';
import {sceneLights} from './scene-lights.mjs';
import {boundInput,verifySceneInputs} from './scene-inputs.mjs';
import {verifyLiveProduction} from './live-production-authority.mjs';
import {abortable,onAbort} from './finite-io.mjs';

const bundleHash='9550960b77d827514fb4b35786615b694b0d1674566857513baef126ea67fa86';
let active=false,generation=0;

export async function sceneState(expectedSources=null,{productionConfigPath=null,signal}={}){
 assert(!active,'One offline scene-state owner per process');
 const grant=productionConfigPath?(await verifyLiveProduction(productionConfigPath,{insideUnit:true,signal})).grant:await verify({signal});
 const archive=grant.resources.renderer_assets.archive;
 if(productionConfigPath)assert(expectedSources,'Production scene requires signed input closure');
 if(expectedSources)await verifySceneInputs(archive,expectedSources);
 active=true;
 const saved=new Map(),canvases=[],sources={};
 const install=(key,value)=>{saved.set(key,Object.getOwnPropertyDescriptor(globalThis,key));Object.defineProperty(globalThis,key,{configurable:true,writable:true,value});};
 const dispose=()=>{for(const [key,descriptor]of saved){if(descriptor)Object.defineProperty(globalThis,key,descriptor);else delete globalThis[key];}active=false;};
 class CommandCanvas{
  constructor(){this.width=300;this.height=150;this.style={};this.commands=[];this.id=canvases.length;canvases.push(this);}
  addEventListener(){} removeEventListener(){}
  getContext(kind){
   assert.equal(kind,'2d','No graphics context in scene-state translation');
   return this.context??=new Proxy({canvas:this},{get:(target,key)=>{
    if(key in target)return target[key];
    if(['measureText','getImageData','putImageData','createImageData','getTransform','isPointInPath'].includes(key))return ()=>{throw Error('Explicit native implementation required: '+key);};
    if(key==='createLinearGradient'||key==='createRadialGradient')return (...args)=>{const gradient={kind:key,args,stops:[]};gradient.addColorStop=(at,color)=>gradient.stops.push([at,color]);return gradient;};
    return (...args)=>{assert(this.commands.length<65536,'Texture command bound');this.commands.push({op:String(key),args:args.map(x=>x instanceof CommandCanvas?{canvas:x.id}:x)});};
   },set:(target,key,value)=>{assert(this.commands.length<65536,'Texture command bound');target[key]=value;this.commands.push({set:String(key),value});return true;}});
  }
 }
 const element=()=>({value:'off',checked:false,hidden:false,textContent:'',style:{},dataset:{},classList:{add(){},remove(){},toggle(){}},addEventListener(){},removeEventListener(){},setAttribute(){},getAttribute(){return null;},getBoundingClientRect(){return {width:1920,height:1080};}});
 const elements=new Map(),canvas=new CommandCanvas();
 let stopCompiler=()=>{},unlink=()=>{};
 try{
  signal?.throwIfAborted();
  install('document',{hidden:false,body:element(),documentElement:element(),querySelector(selector){if(selector==='meta[name="ambient-live"]')return null;if(selector==='#room')return canvas;if(!elements.has(selector))elements.set(selector,element());return elements.get(selector);},querySelectorAll(){return [];},createElement(tag){assert.equal(tag,'canvas');return new CommandCanvas();},addEventListener(){}});
  install('window',globalThis);install('location',{search:'?capture=room',hostname:'127.0.0.1',protocol:'http:',port:''});install('devicePixelRatio',1);
  install('addEventListener',()=>{});install('removeEventListener',()=>{});
  install('ResizeObserver',class{observe(){} disconnect(){}});
  install('requestAnimationFrame',()=>{throw Error('No animation scheduler in offline scene-state translation');});
  install('__ambientRoomCapture',undefined);install('__nativeStateScene',undefined);
  install('__nativeShadowKey',undefined);
  install('__nativeStateRenderer',{domElement:canvas,shadowMap:{},capabilities:{getMaxAnisotropy:()=>1},setPixelRatio(){},setSize(){},setRenderTarget(){},setClearColor(){},clear(){},dispose(){},render(){throw Error('Only native C++ renders pixels');},getContext(){throw Error('No WebGL');}});
  const {build,stop}=createRequire(archive+'/package.json')('esbuild');
  stopCompiler=stop;unlink=onAbort(signal,()=>{void stop();});
  const original=await abortable(build({absWorkingDir:archive,entryPoints:['public/room3d.js'],bundle:true,format:'iife',platform:'browser',write:false,logLevel:'silent',legalComments:'inline'}),signal);
  assert.equal(sha(original.outputFiles[0].contents),bundleHash,'Accepted scene bundle changed');
  signal?.throwIfAborted();
  const built=await abortable(build({absWorkingDir:archive,entryPoints:['public/room3d.js'],bundle:true,format:'esm',platform:'node',write:false,logLevel:'silent',legalComments:'inline',plugins:[{name:'native-state-math',setup(builder){
   builder.onLoad({filter:/OrbitControls\.js$/},()=>({contents:'export class OrbitControls {constructor(){this.target={set(){}};} update(){} dispose(){}}',loader:'js'}));
   builder.onLoad({filter:/room-panorama\.js$/},()=>({contents:'export function makePanorama(renderer,scene){globalThis.__nativeStateScene=scene;return {render(){},dispose(){}};}',loader:'js'}));
   builder.onLoad({filter:/\.js$/},async args=>{const bytes=expectedSources?await boundInput(args.path,expectedSources):await readFile(args.path);let source=bytes.toString('utf8');sources[args.path]=sha(bytes);if(args.path===archive+'/public/room3d.js'){const marker='new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false })';assert.equal(source.split(marker).length,2);source=source.replace(marker,'globalThis.__nativeStateRenderer');const key='const shadowKey=roomShadowStateKey(roomState,seconds,shadowDoors.map(door=>door.rotation.y));';assert.equal(source.split(key).length,2);source=source.replace(key,key+'globalThis.__nativeShadowKey=shadowKey;');}return {contents:source,loader:'js'};});
  }}]}),signal);
  // No compiler service remains in the renderer's shared task/memory budget.
  await stop();
  signal?.throwIfAborted();
  await import('data:text/javascript;base64,'+Buffer.from(built.outputFiles[0].contents).toString('base64')+'#native-state-'+generation++);
  const scene=globalThis.__nativeStateScene,hook=globalThis.__ambientRoomCapture;
  assert(scene?.isScene&&typeof hook?.render==='function','Original scene-state hooks required');
  const objects=[];scene.traverse(object=>objects.push(object));assert(objects.length<=10000);
  const ids=new Map(objects.map((object,index)=>[object,index]));
  let sequence=0,lastSeconds=-1,closed=false;
  return {
   scene,canvases,sources,translation_sha256:sha(built.outputFiles[0].contents),
   sample(snapshot,seconds,playback=null){
    assert(!closed,'Scene-state translator closed');
    assert(Number.isFinite(seconds)&&seconds>=lastSeconds&&seconds<=600,'Ordered finite scene time within 600s');
    // Original roomSnapshot/effectiveRoomRecord/player validators execute in
    // the original hook. This is NOT guest source/clock/replay admission.
    // Include construction paints in frame zero; subsequent frames contain
    // only changed paints. Unchanged cached displays retain their texture.
    try{hook.render(snapshot,seconds,null,false,playback,false);}
    catch(error){closed=true;dispose();throw error;}
    scene.updateMatrixWorld(true);
    const nodes=objects.map(object=>{
     let visible=true;for(let parent=object;parent;parent=parent.parent)visible&&=parent.visible;
     const matrix=object.matrixWorld.toArray();assert(matrix.every(Number.isFinite));
     const list=object.material?(Array.isArray(object.material)?object.material:[object.material]):[];
     return {id:ids.get(object),parent:ids.get(object.parent)??null,name:object.name,type:object.type,visible,matrix,materials:list.map(m=>({color:m.color?.toArray(),emissive:m.emissive?.toArray(),emissiveIntensity:m.emissiveIntensity,opacity:m.opacity,visible:m.visible}))};
    });
    const textures=canvases.filter(c=>c.commands.length).map(c=>({id:c.id,width:c.width,height:c.height,commands:c.commands}));
    assert.equal(typeof globalThis.__nativeShadowKey,'string');
    const frame={schema:1,sequence,seconds,nodes,textures,lights:sceneLights(scene,ids),exposure:globalThis.__nativeStateRenderer.toneMappingExposure,shadow_key:globalThis.__nativeShadowKey,source_admitted:false,pixels_rendered:false};
    assert(Buffer.byteLength(JSON.stringify(frame))<=16777216,'Native state message bound');
    for(const canvas of canvases)canvas.commands=[];
    sequence++;lastSeconds=seconds;return frame;
   },
   dispose(){if(!closed){closed=true;dispose();}},
  };
 }catch(error){dispose();throw error;}finally{unlink();await stopCompiler();}
}
