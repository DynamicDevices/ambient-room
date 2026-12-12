// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {makePanda} from '../public/room-panda.js';
import {followCheerLights} from '../public/room-cheerlights.js';

test('Christmas collar follows CheerLights without changing Panda presence',async()=>{
  const panda=makePanda();let stop;
  try{
    const collar=panda.root.getObjectByName('pandaChristmasCollar');
    assert.equal(collar.visible,false);
    panda.setChristmasMode('on');assert.equal(collar.visible,true);
    assert.equal(panda.root.visible,false,'unknown presence remains hidden');
    panda.setPresence('present');
    assert.equal(panda.root.visible,true);
    const bulbs=[];collar.traverse(item=>{if(item.name==='pandaCollarBulb')bulbs.push(item);});
    assert.equal(bulbs.length,12);
    const observedAt=new Date().toISOString();
    stop=followCheerLights(panda.cheerlights,{fetcher:async()=>({ok:true,json:async()=>({schema:1,status:'fresh',color:'#00ff80',observedAt})})});
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(panda.cheerlights.material.color.getHexString(),'00ff80');
    assert.equal(panda.cheerlights.material.emissive.getHexString(),'00ff80');
    assert.equal(panda.cheerlights.material.emissiveIntensity,.8);
    assert.equal(panda.cheerlights.light.color.getHexString(),'00ff80');
    panda.animate(3);assert.equal(collar.parent.name,'pandaLounge');
    panda.setChristmasMode('off');assert.equal(collar.visible,false);
    assert.equal(panda.root.visible,true,'Christmas off does not hide Panda');
    panda.setChristmasMode('on');panda.setPresence('absent');assert.equal(panda.root.visible,false);
    assert.throws(()=>panda.setChristmasMode('yes'));
    stop();stop=null;assert.equal(panda.cheerlights.light.intensity,0);
  }finally{stop?.();panda.dispose();}
});

test('Panda has the supplied markings and needs explicit presence',()=>{
  const panda=makePanda();
  try{
    assert.equal(panda.root.visible,false);
    assert.equal(panda.root.userData.presence,'unknown');
    for(const name of ['foreheadBlaze','blackEar','earFeather','whiteCoat','tongue','whiteMuzzle'])assert.ok(panda.root.getObjectByName(name),name);
    assert.equal(panda.root.getObjectByName('foreheadBlaze').material.color.getHexString(),'eee9dc');
    assert.equal(panda.root.getObjectByName('blackEar').material.color.getHexString(),'222528');
    panda.setPresence('present');assert.equal(panda.root.visible,true);
    const bounds=new THREE.Box3().setFromObject(panda.root);
    assert.ok(bounds.min.y>=0);assert.ok(bounds.max.y<.7);
    assert.ok(bounds.min.x>.26 && bounds.max.x<1.58);
    panda.animate(1);const breathing=panda.root.getObjectByName('pandaBody').scale.y;
    assert.ok(breathing>1 && breathing<1.02);
    panda.setPresence('unknown');assert.equal(panda.root.visible,false);
    panda.setPresence('absent');assert.equal(panda.root.visible,false);
    assert.throws(()=>panda.setPresence('detected'));
    assert.throws(()=>panda.animate(NaN));
  }finally{panda.dispose();}
});

test('Panda lounges safely on the rug and pokes a long tongue in and out',()=>{
  const panda=makePanda();
  try{
    panda.setPresence('present');
    const pose=panda.root.getObjectByName('pandaLounge');
    const tongue=panda.root.getObjectByName('pandaTongue');
    const rolls=[],extensions=[];
    let hidden=false;
    for(let i=0;i<=600;i++){
      panda.animate(i/10);
      const facing=panda.root.getObjectByName('pandaHead').getWorldDirection(new THREE.Vector3());
      assert.ok(facing.z>.6 && facing.y>-.25,'face stays visible, not pitched into the rug');
      const bounds=new THREE.Box3().setFromObject(panda.root);
      assert.ok(bounds.min.y>=0,`above floor at ${i/10}`);
      assert.ok(bounds.max.y<.7);
      assert.ok(bounds.min.x>.26 && bounds.max.x<1.58);
      assert.ok(bounds.min.z>.2 && bounds.max.z<1.5);
      rolls.push(pose.rotation.z);extensions.push(tongue.scale.y);
      hidden ||= !tongue.visible;
    }
    assert.ok(Math.max(...rolls)-Math.min(...rolls)>.18);
    assert.ok(Math.max(...extensions)>.99);
    assert.ok(hidden);
    assert.equal(panda.root.getObjectByName('tongue').scale.y,.075);
    const tufts=[];panda.root.traverse(object=>{if(object.name==='coatFeather')tufts.push(object);});
    assert.equal(tufts.length,1,'static coat tufts share a draw, not less fur');
    assert.equal(tufts[0].count,80,'Panda stays a bundle of fluff');
    panda.setPresence('absent');panda.animate(17);
    assert.equal(panda.root.visible,false);
    assert.equal(tongue.visible,false);
    assert.equal(panda.root.getObjectByName('pandaBody').scale.y,1);
    const reset=pose.rotation.toArray();panda.animate(39);
    assert.deepEqual(pose.rotation.toArray(),reset);
    panda.setPresence('present');panda.animate(3);
    panda.setPresence('unknown');assert.equal(tongue.visible,false);
    assert.throws(()=>panda.animate(Infinity));
  }finally{panda.dispose();}
});

test('fur instances preserve every ellipsoid and follow the original animated parents',()=>{
  const panda=makePanda(),expected=new Map();
  const add=(name,scale,position,tilt=0)=>{
    if(!expected.has(name))expected.set(name,[]);
    const object=new THREE.Object3D();object.scale.set(...scale);object.position.set(...position);object.rotation.z=tilt;object.updateMatrix();
    expected.get(name).push(object.matrix);
  };
  for(let i=0;i<80;i++){
    const v=-.55+(i+.5)/80*1.55,angle=i*2.39996323,r=Math.sqrt(1-v*v);
    add('coatFeather',[.025,.035,.055],[Math.cos(angle)*r*.15,.145+v*.10,-.045+Math.sin(angle)*r*.225],Math.sin(angle)*.55);
  }
  for(let i=0;i<9;i++){
    const angle=(i-4)*.22;
    add('chestFeather',[.04,.075,.05],[Math.sin(angle)*.10,.19-Math.abs(i-4)*.007,.145],-angle*.55);
  }
  for(let i=0;i<5;i++)add('tailPlume',[.035,.04,.14],[-.12-i*.011,.075+i*.015,-.14],-.25-i*.08);
  for(const side of [-1,1])for(let i=0;i<6;i++)add('earFeather',[.017,.084-i*.004,.015],
    [side*(.14+i*.014),.018-i*.009,.022+i*.002],side*(.35+i*.10));
  const disposed=[];
  try{
    for(const [name,matrices] of expected){
      const batch=panda.root.getObjectByName(name);
      assert.equal(batch.isInstancedMesh,true);assert.equal(batch.count,matrices.length);
      assert.equal(batch.geometry,panda.root.getObjectByName('whiteCoat').geometry);
      assert.equal(batch.material,panda.root.getObjectByName(name==='earFeather'?'blackEar':'whiteCoat').material);
      assert.equal(batch.castShadow,true);assert.equal(batch.receiveShadow,true);
      assert.equal(batch.parent.name,name==='earFeather'?'pandaHead':'pandaBody');
      batch.addEventListener('dispose',()=>disposed.push(name));
      matrices.forEach((expected,index)=>{
        const actual=new THREE.Matrix4();batch.getMatrixAt(index,actual);
        actual.elements.forEach((value,offset)=>assert.ok(Math.abs(value-expected.elements[offset])<1e-7));
      });
    }
    panda.setPresence('present');panda.animate(6.5);panda.root.updateMatrixWorld(true);
    const body=panda.root.getObjectByName('pandaBody'),batch=panda.root.getObjectByName('coatFeather');
    assert.deepEqual(batch.matrixWorld.elements,body.matrixWorld.elements);
  }finally{panda.dispose();}
  assert.deepEqual(disposed,[...expected.keys()]);
});
