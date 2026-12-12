// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {addWorkshop} from '../public/room-workshop.js';
import {applyCheerLights} from '../public/room-cheerlights.js';

test('workshop receivers use the existing RGB light, keep neutral materials and add no lights',()=>{
  const room=new THREE.Group(),materials=new Map(),geometry=new THREE.BoxGeometry(1,1,1);
  const mat=(name,color,options={})=>{
    const material=new THREE.MeshStandardMaterial({color,...options});materials.set(name,material);return material;
  };
  const box=(w,h,d,x,y,z,material,parent=room)=>{
    const mesh=new THREE.Mesh(geometry,material);mesh.scale.set(w,h,d);mesh.position.set(x,y,z);parent.add(mesh);return mesh;
  };
  // Geometry is incidental here: this checks the actual workshop's receiver
  // materials/source wiring, not a render, shape, occlusion or lighting proof.
  const cyl=(r1,r2,h,x,y,z,material,parent=room)=>box(r1*2,h,r2*2,x,y,z,material,parent);
  const sphere=(r,x,y,z,material,parent=room)=>box(r*2,r*2,r*2,x,y,z,material,parent);
  const rod=(a,b,r,material,parent=room)=>box(r*2,r*2,r*2,...a,material,parent);
  const workshop=addWorkshop({room,box,cyl,sphere,rod,mat,
    black:mat('black','#20242a'),trim:mat('trim','#dddcd5'),metal:mat('metal','#787e83'),screen:mat('screen','#203847')});
  try{
    const lights=[];room.traverse(object=>{if(object.isLight)lights.push(object);});
    assert.deepEqual(lights,[workshop.cheerlights.light]);
    const holes=room.getObjectByName('toolRacks').children.filter(object=>object.name==='toolRackHoles');
    assert.equal(holes.length,2);
    for(const batch of holes){
      assert.equal(batch.geometry,geometry,'retain factory geometry, including unit-box factories');
      const transform=new THREE.Matrix4(),scale=new THREE.Vector3();batch.getMatrixAt(0,transform);scale.setFromMatrixScale(transform);
      scale.toArray().forEach((value,index)=>assert.ok(Math.abs(value-[.012,.026,.004][index])<1e-8));
    }
    const wood=materials.get('benchWood'),printer=materials.get('printerWhite');
    assert.equal(wood.roughness,.62);assert.equal(printer.roughness,.52);
    const original=[wood.color.getHexString(),printer.color.getHexString()];
    for(const colour of ['#ff0044','#00aaff',null]){
      applyCheerLights(workshop.cheerlights,colour,.8);
      assert.deepEqual([wood.color.getHexString(),printer.color.getHexString()],original);
      assert.equal(wood.emissive.getHex(),0);assert.equal(printer.emissive.getHex(),0);
      assert.equal(lights[0].intensity,colour?.8*.35:0);
      if(colour===null)assert.equal(lights[0].color.getHex(),0);
    }
  }finally{geometry.dispose();for(const material of materials.values())material.dispose();}
});
