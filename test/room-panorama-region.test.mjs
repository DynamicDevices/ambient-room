// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {makePanorama} from '../public/room-panorama.js';

function fixture(){
  const calls=[];
  const renderer={toneMappingExposure:1.05,readRenderTargetPixels(target,x,y,w,h,pixels,face){
    calls.push({x,y,w,h,face,type:pixels.constructor.name});pixels.fill(123);
  }};
  return {calls,panorama:makePanorama(renderer,new THREE.Scene(),{width:16,height:8,faceSize:8})};
}
test('cube readback uses exact bounded raw half-float face coordinates',()=>{
  const {calls,panorama}=fixture();
  try{
    const bytes=panorama.readCubeRegion(1,2,3,4,5);
    assert.ok(bytes instanceof Uint16Array);assert.equal(bytes.length,4*5*4);
    assert.ok(bytes.every(value=>value===123));
    assert.deepEqual(calls,[{face:1,x:2,y:3,w:4,h:5,type:'Uint16Array'}]);
  }finally{panorama.dispose();}
});
test('invalid cube regions are rejected before invoking the graphics backend',()=>{
  const {calls,panorama}=fixture();
  try{
    for(const args of [[-1,0,0,1,1],[6,0,0,1,1],[true,0,0,1,1],
      [1,-1,0,1,1],[1,0,0,0,1],[1,7,0,2,1],[1,0,7,1,2],[1,0,0,1.5,1]]){
      assert.throws(()=>panorama.readCubeRegion(...args),/Bounded cube region/);
    }
    assert.deepEqual(calls,[]);
  }finally{panorama.dispose();}
});

test('only an opaque colour background selects complete-room coverage on every output path',()=>{
  const scene=new THREE.Scene(),draws=[];
  const renderer={toneMappingExposure:1.05,setPixelRatio(){},setSize(){},setRenderTarget(){},
    render(screen){
      const shader=screen.children[0].material;
      draws.push({opaque:shader.uniforms.opaqueBackground.value,fragment:shader.fragmentShader});
    },readRenderTargetPixels(target,x,y,w,h,pixels){pixels.fill(0);}};
  const update=THREE.CubeCamera.prototype.update;
  THREE.CubeCamera.prototype.update=()=>{};
  const panorama=makePanorama(renderer,scene,{width:16,height:8,faceSize:8});
  try{
    for(const background of [new THREE.Color('#303641'),null,new THREE.Texture(),new THREE.Color('#000000')]){
      scene.background=background;
      for(const options of [{},{readPixels:true},{readLinearPixels:true}]){
        panorama.render(options);
        const draw=draws.at(-1);
        assert.equal(draw.opaque,background?.isColor===true);
        assert.match(draw.fragment,/if\s*\(opaqueBackground\)/);
      }
    }
  }finally{panorama.dispose();THREE.CubeCamera.prototype.update=update;}
});

for(const fail of [false,true])test(`projection probe preserves weight alpha and restores room coverage (failure=${fail})`,()=>{
  const scene=new THREE.Scene();scene.background=new THREE.Color('#303641');
  const draws=[];let currentTarget=null,probe=false,linearShader;
  const renderer={toneMappingExposure:1.05,setPixelRatio(){},setSize(){},
    getRenderTarget(){return currentTarget;},setRenderTarget(value){currentTarget=value;},
    render(screen){
      const shader=screen.children[0].material;
      if(shader.uniforms.opaqueBackground){
        linearShader=shader;draws.push(shader.uniforms.opaqueBackground.value);
        if(probe&&fail)throw new Error('injected projection failure');
      }
    },readRenderTargetPixels(target,x,y,w,h,pixels){pixels.fill(0);}};
  const update=THREE.CubeCamera.prototype.update;THREE.CubeCamera.prototype.update=()=>{};
  const panorama=makePanorama(renderer,scene,{width:16,height:8,faceSize:8});
  try{
    panorama.render({readLinearPixels:true});assert.equal(draws.at(-1),true);
    const target=currentTarget;probe=true;
    if(fail)assert.throws(()=>panorama.readCubeWeights(1,{x:0,y:0,width:2,height:2}),/injected/);
    else panorama.readCubeWeights(1,{x:0,y:0,width:2,height:2});
    assert.equal(draws.at(-1),false);
    assert.equal(linearShader.uniforms.opaqueBackground.value,true);
    assert.equal(currentTarget,target);
    probe=false;panorama.render({readLinearPixels:true});assert.equal(draws.at(-1),true);
  }finally{panorama.dispose();THREE.CubeCamera.prototype.update=update;}
});
