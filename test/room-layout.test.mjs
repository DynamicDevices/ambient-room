// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { ROOM_LAYOUT, placeRoomObject } from '../public/room-layout.js';
import { addWorkshop } from '../public/room-workshop.js';

test('named layout anchors are immutable, finite and inside the approximate footprint', () => {
  for(const [name,anchor] of Object.entries(ROOM_LAYOUT)){
    const object=placeRoomObject(new THREE.Group(),name);
    assert.deepEqual(object.position.toArray(),anchor.position);
    assert.ok(object.position.toArray().every(Number.isFinite));
    assert.ok(Math.abs(object.position.x)<2.25 && Math.abs(object.position.z)<2.4);
    assert.equal(object.rotation.y,anchor.rotationY);
    assert.ok(Object.isFrozen(anchor.position));
  }
  assert.throws(()=>placeRoomObject(new THREE.Group(),'__proto__'),TypeError);
  assert.notDeepEqual(ROOM_LAYOUT.workingDesk.position,ROOM_LAYOUT.guestDesk.position);
  assert.ok(Math.abs(ROOM_LAYOUT.guestDesk.position[2]-ROOM_LAYOUT.guestCouch.position[2])<1);
});

test('return shelving crosses the main bench and tool racks sit on the wardrobe side', () => {
  const {solderingDesk,printerReturn,toolRacks,printerWardrobe}=ROOM_LAYOUT;
  assert.ok(Math.abs(Math.cos(solderingDesk.rotationY-printerReturn.rotationY))<1e-10);
  assert.equal(toolRacks.rotationY,Math.PI);
  assert.equal(toolRacks.position[0],printerWardrobe.position[0]);
  assert.ok(toolRacks.position[2]<printerWardrobe.position[2]);
});

test('workshop produces separate printer, wardrobe and tool assemblies without WebGL', () => {
  const room=new THREE.Group(),materials={};
  const mat=(name,color,options={})=>materials[name]??=new THREE.MeshStandardMaterial({color,...options});
  function mesh(geometry,x,y,z,material,parent){
    const result=new THREE.Mesh(geometry,material);result.position.set(x,y,z);result.castShadow=true;result.receiveShadow=true;parent.add(result);return result;
  }
  const box=(w,h,d,x,y,z,m,p)=>mesh(new THREE.BoxGeometry(w,h,d),x,y,z,m,p);
  const cyl=(a,b,h,x,y,z,m,p)=>mesh(new THREE.CylinderGeometry(a,b,h,6),x,y,z,m,p);
  const sphere=(r,x,y,z,m,p)=>mesh(new THREE.SphereGeometry(r,6,4),x,y,z,m,p);
  const rod=(a,b,r,m,p)=>{const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b);return cyl(r,r,start.distanceTo(end),...start.add(end).multiplyScalar(.5).toArray(),m,p);};
  const {led,cheerlights,wardrobe}=addWorkshop({room,box,cyl,rod,sphere,mat,black:mat('black','#222222'),trim:mat('trim','#eeeeee'),metal:mat('metal','#888888'),screen:mat('screen','#123456')});
  assert.deepEqual(room.children.map(child=>child.name),['printerReturn','toolRacks','printerWardrobe']);
  assert.equal(led,materials.led);
  const holeBatches=room.getObjectByName('toolRacks').children.filter(child=>child.name==='toolRackHoles');
  assert.equal(holeBatches.length,2);
  assert.deepEqual(holeBatches.map(batch=>batch.count),[56,56]);
  assert.deepEqual(holeBatches.map(batch=>batch.material),[materials.black,materials.metal]);
  for(const batch of holeBatches){
    assert.ok(batch.isInstancedMesh);
    assert.equal(batch.castShadow,true);assert.equal(batch.receiveShadow,true);
    assert.deepEqual(batch.geometry.parameters,{width:.012,height:.026,depth:.004,widthSegments:1,heightSegments:1,depthSegments:1});
    for(let index=0;index<batch.count;index++){
      const matrix=new THREE.Matrix4();batch.getMatrixAt(index,matrix);
      const row=(batch.material===materials.black?1:0)+2*Math.floor(index/28),cell=index%28;
      const expected=[-.25+Math.floor(cell/4)*.082,.5+row*.43-.14+(cell%4)*.085,.017];
      matrix.elements.forEach((value,offset)=>assert.ok(Math.abs(value-(offset===12?expected[0]:offset===13?expected[1]:offset===14?expected[2]:offset%5===0?1:0))<1e-6));
    }
  }
  assert.notEqual(cheerlights.material,led);
  assert.equal(cheerlights.mesh.parent,room.getObjectByName('printerReturn'));
  assert.equal(cheerlights.mesh.position.y,1.472);
  const pixels=cheerlights.mesh.parent.children.filter(child=>child.name==='cheerlightsPixel');
  assert.equal(pixels.length,32);
  assert.ok(pixels.every(pixel=>pixel.material===cheerlights.material && pixel.position.y<1.472));
  assert.equal(cheerlights.material.emissiveIntensity,0);
  cheerlights.material.emissive.set('#800080');
  assert.notEqual(led.emissive.getHexString(),cheerlights.material.emissive.getHexString());
  assert.ok(room.getObjectByName('printerWardrobe').children.length>20);
  const left=wardrobe.root.getObjectByName('wardrobeDoorLeft'),right=wardrobe.root.getObjectByName('wardrobeDoorRight');
  assert.equal(left.rotation.y,0);assert.equal(right.rotation.y,0);
  assert.equal(wardrobe.root.userData.door,'closed');
  const a1=room.getObjectByName('a1Assembly');
  assert.equal(a1.rotation.y,Math.PI/2);
  wardrobe.setDoor('open',{immediate:true});
  const leftHinge=left.position.clone(),rightHinge=right.position.clone();
  wardrobe.setDoor('closed');wardrobe.animate(0);wardrobe.animate(.1);
  assert.ok(right.rotation.y>0 && right.rotation.y<1.35);
  for(let i=2;i<=40;i++)wardrobe.animate(i/10);
  assert.equal(left.rotation.y,0);assert.equal(right.rotation.y,0);
  assert.deepEqual(left.position,leftHinge);assert.deepEqual(right.position,rightHinge);
  wardrobe.setDoor('open');for(let i=41;i<=80;i++)wardrobe.animate(i/10);
  assert.equal(left.rotation.y,-1.35);assert.equal(right.rotation.y,1.35);
  wardrobe.setDoor('closed',{immediate:true});assert.equal(right.rotation.y,0);
  assert.equal(wardrobe.root.userData.door,'closed');
  assert.throws(()=>wardrobe.setDoor('toggle'));assert.throws(()=>wardrobe.animate(Infinity));
  let count=0;
  room.traverse(object=>{assert.ok(object.position.toArray().every(Number.isFinite));if(object.isMesh){count+=object.isInstancedMesh?object.count:1;object.geometry.computeBoundingBox();assert.ok(!object.geometry.boundingBox.isEmpty());object.geometry.dispose();}});
  assert.ok(count>150);
  Object.values(materials).forEach(material=>material.dispose());
});
