// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import * as THREE from 'three';
import {makePanda} from './room-panda.js';
import {makeRiley} from './room-riley.js';
import {makeScalextric} from './room-scalextric.js';

// Approximate central floor placement. Legacy export name retained for callers.
// Keep both pets with their rug when moving the shared rug/race activity area.
export const BAY_CORNER=Object.freeze({
  position:Object.freeze([-.15,0,-.15]),
  rug:Object.freeze({width:1.6,depth:2.8}),
  race:Object.freeze([.1,0,-.7]),
  panda:Object.freeze([-.32,.052,-.49]),
  riley:Object.freeze([.03,.033,-.98])
});

export function makeBayCorner(){
  const root=new THREE.Group();root.name='bayCorner';root.position.set(...BAY_CORNER.position);
  const resting=new THREE.Group();resting.name='bayRestingArea';root.add(resting);
  const rug=new THREE.Group();rug.name='bayWindowRug';resting.add(rug);
  // Original procedural pile inspired by image18's cream/oatmeal upper surface.
  // No photo pixels, folded backing pattern or private background are embedded.
  let seed=18018;const random=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;};
  const pixels=new Uint8Array(64*64*4);
  for(let i=0;i<pixels.length;i+=4){const shade=.96+random()*.08;pixels[i]=Math.min(255,196*shade);pixels[i+1]=Math.min(255,185*shade);pixels[i+2]=Math.min(255,161*shade);pixels[i+3]=255;}
  const texture=new THREE.DataTexture(pixels,64,64);texture.colorSpace=THREE.SRGBColorSpace;
  texture.wrapS=texture.wrapT=THREE.RepeatWrapping;texture.repeat.set(3,4);texture.magFilter=THREE.LinearFilter;texture.needsUpdate=true;
  const material=new THREE.MeshStandardMaterial({color:'#ffffff',map:texture,bumpMap:texture,bumpScale:.002,roughness:1});
  const backingGeometry=new THREE.BoxGeometry(BAY_CORNER.rug.width,.018,BAY_CORNER.rug.depth);
  const backing=new THREE.Mesh(backingGeometry,material);backing.name='rugFlatBacking';backing.position.y=.016;backing.receiveShadow=true;rug.add(backing);
  // Soft, overlapping fibres lying down, not upright pointed cones.
  const pileMaterial=new THREE.MeshStandardMaterial({color:'#ffffff',roughness:1});
  const pileGeometry=new THREE.SphereGeometry(.013,6,4);
  const pile=new THREE.InstancedMesh(pileGeometry,pileMaterial,1800);pile.name='rugShagPile';pile.receiveShadow=true;
  const transform=new THREE.Object3D(),color=new THREE.Color();
  for(let i=0;i<pile.count;i++){
    transform.position.set((random()-.5)*(BAY_CORNER.rug.width-.045),.027,(random()-.5)*(BAY_CORNER.rug.depth-.045));
    transform.rotation.set(0,random()*Math.PI,0);
    transform.scale.set(.75+random()*.5,.3+random()*.25,1+random()*.6);transform.updateMatrix();pile.setMatrixAt(i,transform.matrix);
    color.set('#c7bca4').multiplyScalar(.96+random()*.08);pile.setColorAt(i,color);
  }
  pile.instanceMatrix.needsUpdate=true;rug.add(pile);
  const panda=makePanda(),riley=makeRiley();
  panda.root.position.set(...BAY_CORNER.panda);riley.root.position.set(...BAY_CORNER.riley);
  resting.add(panda.root,riley.root);
  const race=makeScalextric();race.root.position.set(...BAY_CORNER.race);root.add(race.root);
  return {
    root,rug,panda,riley,resting,race,
    setRaceMode(value){race.setMode(value);resting.visible=value==='off';},
    animate(seconds){if(race.root.visible)race.animate(seconds);else{panda.animate(seconds);riley.animate(seconds);}},
    dispose(){panda.dispose();riley.dispose();race.dispose();backingGeometry.dispose();pileGeometry.dispose();material.dispose();pileMaterial.dispose();texture.dispose();}
  };
}
