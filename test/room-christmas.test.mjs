// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {makeChristmasRoom} from '../public/room-christmas.js';
import {makePanda} from '../public/room-panda.js';
import {applyCheerLights,followCheerLights} from '../public/room-cheerlights.js';
import {createPreviewState,setPreviewValue} from '../public/room-state.js';

test('Christmas is a removable layer with an angel, presents and cards',()=>{
  const christmas=makeChristmasRoom();
  try{
    assert.equal(christmas.root.visible,false);
    const counts={};christmas.root.traverse(item=>{counts[item.name]=(counts[item.name]||0)+1;});
    assert.equal(counts.christmasBulb,64);assert.equal(counts.christmasPresent,3);assert.equal(counts.christmasCard,9);
    assert.equal(counts.christmasGarland,2);assert.ok(christmas.root.getObjectByName('treeAngel'));
    assert.equal(counts.angelWing,2);assert.equal(counts.angelHalo,1);
    assert.equal(christmas.root.getObjectByName('treeStar'),undefined);
    christmas.setMode('on');assert.equal(christmas.root.visible,true);
    const bounds=new THREE.Box3().setFromObject(christmas.root);
    assert.ok(bounds.min.y>=0 && bounds.max.y<2.65);
    assert.ok(bounds.min.x>-2.25 && bounds.max.x<2.25);
    assert.ok(bounds.min.z>-2.65 && bounds.max.z<2.4);
    christmas.setMode('off');assert.equal(christmas.root.visible,false);
    assert.throws(()=>christmas.setMode('maybe'));
    const initial=createPreviewState(),updated=setPreviewValue(initial,'christmas.mode','off');
    assert.equal(initial.christmas.mode,'on');assert.equal(updated.christmas.mode,'off');
    assert.deepEqual(updated.lights,initial.lights);
  }finally{christmas.dispose();}
});

test('gentle twinkle preserves the shared colour and cannot revive missing CheerLights',()=>{
  const christmas=makeChristmasRoom();
  try{
    applyCheerLights(christmas.cheerlights,'#4080ff',.8);
    christmas.animate(0);
    const bulbs=christmas.cheerlights.materials.slice(1);
    const first=bulbs.map(mat=>mat.emissiveIntensity);
    assert.equal(bulbs.length,64);
    assert.ok(new Set(first).size>1);
    assert.ok(bulbs.every(mat=>mat.emissive.getHexString()==='4080ff'&&mat.emissiveIntensity>=.8*.65&&mat.emissiveIntensity<=.8));
    christmas.animate(1);
    assert.notDeepEqual(bulbs.map(mat=>mat.emissiveIntensity),first);
    christmas.animate(4);
    bulbs.forEach((mat,i)=>assert.ok(Math.abs(mat.emissiveIntensity-first[i])<1e-12));
    applyCheerLights(christmas.cheerlights,null,.8);christmas.animate(5);
    assert.ok(bulbs.every(mat=>mat.emissiveIntensity===0&&mat.emissive.getHexString()==='000000'));
    assert.throws(()=>christmas.animate(NaN),TypeError);
  }finally{christmas.dispose();}
});

test('cards are centred on the exposed wall, clear of wardrobe and door',()=>{
  const christmas=makeChristmasRoom();
  try{
    const cards=[],pegs=[];
    christmas.root.traverse(item=>{if(item.name==='christmasCard')cards.push(item);if(item.name==='cardPeg')pegs.push(item);});
    assert.equal(cards.length,9);assert.equal(pegs.length,9);
    assert.ok(Math.abs(cards.reduce((sum,item)=>sum+item.position.x,0)/cards.length+.25)<1e-10);
    for(let i=0;i<cards.length;i++){
      const bounds=new THREE.Box3().setFromObject(cards[i]);
      assert.ok(bounds.min.x>-1.2 && bounds.max.x<.65);
      assert.ok(bounds.min.y>1.98 && bounds.max.y<2.4);
      assert.equal(cards[i].position.z,2.3);
      assert.equal(cards[i].position.x,pegs[i].position.x);
    }
  }finally{christmas.dispose();}
});

test('one CheerLights observation drives tree, shelf and Panda; stale feed clears all three',async()=>{
  const christmas=makeChristmasRoom(),panda=makePanda(),strip={material:new THREE.MeshStandardMaterial(),light:new THREE.PointLight()};
  const targets=[strip,christmas.cheerlights,panda.cheerlights];
  let calls=0;
  const tick=()=>new Promise(resolve=>setImmediate(resolve));
  const stop=followCheerLights(targets,{fetcher:async()=>{
    calls++;return Response.json({schema:1,color:'#00ff00',status:'fresh',observedAt:new Date().toISOString()});
  }});
  try{
    await tick();assert.equal(calls,1);
    for(const target of targets){
      assert.equal(target.material.emissive.getHexString(),'00ff00');assert.ok(target.light.intensity>0);
      for(const material of target.materials??[target.material])assert.equal(material.color.getHexString(),'00ff00');
    }
    christmas.setMode('on');assert.ok(christmas.cheerlights.light.intensity>0);
    christmas.setMode('off');assert.equal(christmas.root.visible,false);
  }finally{stop();}
  for(const target of targets)assert.equal(target.light.intensity,0);
  const stale=followCheerLights(targets,{fetcher:async()=>Response.json({schema:1,color:'#ff0000',status:'stale',observedAt:new Date().toISOString()})});
  try{
    await tick();christmas.animate(3);
    for(const target of targets){
      assert.equal(target.light.intensity,0);
      for(const material of target.materials??[target.material]){
        assert.equal(material.color.getHexString(),'d9ddd9');
        assert.equal(material.emissive.getHexString(),'000000');
        assert.equal(material.emissiveIntensity,0);
      }
    }
  }finally{stale();strip.material.dispose();panda.dispose();christmas.dispose();}
});

test('unknown CheerLights appearance is neutral and independent of prior live colour',()=>{
  const targets=Array.from({length:3},()=>({material:new THREE.MeshStandardMaterial(),light:new THREE.PointLight()}));
  try{
    for(const prior of ['#ff0000','#00ff80','#0000ff']){
      applyCheerLights(targets,prior,.8);
      for(const missing of [null,'unknown','unavailable','#nothex']){
        applyCheerLights(targets,missing,.8);
        for(const target of targets){
          assert.equal(target.material.color.getHexString(),'d9ddd9');
          assert.equal(target.material.emissive.getHexString(),'000000');
          assert.equal(target.light.color.getHexString(),'000000');
          assert.equal(target.material.emissiveIntensity,0);assert.equal(target.light.intensity,0);
        }
      }
    }
    applyCheerLights(targets,'#00ff80',.8);
    for(const target of targets){
      assert.equal(target.material.color.getHexString(),'00ff80');
      assert.ok(target.light.intensity>0);
    }
  }finally{for(const target of targets)target.material.dispose();}
});
