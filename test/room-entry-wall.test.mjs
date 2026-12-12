// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {makeRoomEntryWall,makeGuestWall} from '../public/room-entry-wall.js';

function fixture(){
  const material=new THREE.MeshStandardMaterial();
  const root=makeRoomEntryWall({wall:material,trim:material,metal:material,inset:material});
  root.updateMatrixWorld(true);return root;
}
test('room doorway turns onto the working-couch wall at the same corner',()=>{
  const root=fixture(),door=root.getObjectByName('roomDoor');
  const position=door.getWorldPosition(new THREE.Vector3());
  assert.ok(Math.abs(position.x-2.20)<1e-10);
  assert.ok(Math.abs(position.z-1.85)<1e-10);
  const facing=new THREE.Vector3(0,0,-1).transformDirection(door.matrixWorld);
  assert.ok(facing.distanceTo(new THREE.Vector3(-1,0,0))<1e-10);
  assert.equal(door.geometry.parameters.width,.9);
  assert.equal(door.geometry.parameters.height,2.12);
});
test('door is on the perpendicular return, not the guest-couch and radiator wall',()=>{
  const entry=fixture(),door=entry.getObjectByName('roomDoor');
  const guest=makeGuestWall(new THREE.MeshStandardMaterial());
  guest.updateMatrixWorld(true);
  const doorFacing=new THREE.Vector3(0,0,-1).transformDirection(door.matrixWorld);
  const guestFacing=new THREE.Vector3(0,0,1).transformDirection(guest.matrixWorld);
  assert.ok(Math.abs(doorFacing.dot(guestFacing))<1e-10,'walls meet at right angles');
  const position=door.getWorldPosition(new THREE.Vector3());
  assert.ok(position.x>2,'door stays on the side wall');
  assert.ok(guest.position.z-position.z>0 && guest.position.z-position.z<.7,
    'door stays near the shared corner');
  assert.equal(guest.geometry.type,'PlaneGeometry','guest wall stays uninterrupted');
});
test('wall and skirting have a real gap instead of passing through the door',()=>{
  const root=fixture();
  for(const name of ['entryWallBaySide','entryWallCornerSide','entrySkirtingBaySide','entrySkirtingCornerSide']){
    const mesh=root.getObjectByName(name),half=mesh.geometry.parameters.width/2;
    const low=mesh.position.x-half,high=mesh.position.x+half;
    assert.ok(high<=-.45+1e-10 || low>=.45-1e-10,name);
  }
  const door=root.getObjectByName('roomDoor');
  const header=root.getObjectByName('entryWallHeader');
  assert.ok(Math.abs((header.position.y-header.geometry.parameters.height/2)-(door.position.y+door.geometry.parameters.height/2))<1e-10);
  assert.equal(root.children.filter(child=>child.name==='roomDoorJamb').length,2);
  assert.ok(root.getObjectByName('roomDoorLintel'));
});
test('guest-couch wall is one continuous surface without an old doorway join',()=>{
  const wall=makeGuestWall(new THREE.MeshStandardMaterial());
  assert.equal(wall.geometry.type,'PlaneGeometry');
  assert.equal(wall.geometry.parameters.width,4.5);
  assert.equal(wall.geometry.parameters.height,2.65);
  assert.deepEqual(wall.position.toArray(),[0,1.325,2.4]);
  assert.equal(wall.material.side,THREE.FrontSide);
  assert.equal(wall.rotation.y,Math.PI);
});
test('entry assembly stays inside the original wall footprint and hides as one group',()=>{
  const root=fixture(),bounds=new THREE.Box3().setFromObject(root);
  assert.ok(Math.abs(bounds.min.z-(-2.05))<1e-6);
  assert.ok(Math.abs(bounds.max.z-2.4)<1e-6);
  assert.ok(root.children.every(child=>child.parent===root && child.castShadow));
  root.visible=false;
  assert.equal(root.getObjectByName('roomDoor').parent.visible,false);
});
