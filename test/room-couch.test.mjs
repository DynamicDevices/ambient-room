// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { settleCouchPillow } from '../public/room-couch.js';

function mesh(w,h,d,x,y,z) {
  const result=new THREE.Mesh(new THREE.BoxGeometry(w,h,d));
  result.position.set(x,y,z); return result;
}
function bounds(mesh) {
  mesh.geometry.computeBoundingBox();mesh.updateMatrix();
  return mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrix);
}
for(const [width,depth,x,z,rotation] of [[.48,.16,-.65,.19,.12],[.43,.18,.45,.15,-.16]]) {
  test(`rotated ${width}m cushion rests on the bare bevelled seat and clears backrest`,()=>{
    // Include the real extruder's25mm bevel on every side, not just nominal size.
    const pillow=mesh(width+.05,.43+.05,depth+.05,x,.81,z);
    pillow.rotation.z=rotation;
    const backrest=mesh(2.35,.67,.27,0,.72,.36);
    const seats=[-.7,0,.7].map(x=>mesh(.7,.21,.71,x,.54,-.06));
    assert.ok(bounds(pillow).min.y<bounds(seats[0]).max.y,'old placement intersects seat');
    settleCouchPillow(pillow,{backrest,supports:seats});
    const fixed=bounds(pillow),back=bounds(backrest);
    assert.ok(fixed.max.z<=back.min.z-.0019);
    assert.ok(seats.every(seat=>fixed.min.y>=bounds(seat).max.y+.0019));
    assert.ok(Math.abs(fixed.min.y-bounds(seats[0]).max.y-.002)<1e-7,'rests on bare seat, not floating above a removed throw');
    const original=pillow.position.clone();
    settleCouchPillow(pillow,{backrest,supports:seats});
    assert.ok(pillow.position.distanceTo(original)<1e-7,'settling is idempotent');
    // Both couches share the fitted local geometry; room rotation and cloning
    // must not move cushions back into either couch.
    const sofa=new THREE.Group();sofa.add(pillow,backrest,...seats);
    const guest=sofa.clone(true);guest.rotation.y=Math.PI/2;guest.scale.x=.8;
    const [guestPillow,guestBack]=guest.children;
    assert.ok(bounds(guestPillow).max.z<bounds(guestBack).min.z);
  });
}

test('unsupported cushions and invalid clearances are refused',()=>{
  const pillow=mesh(.5,.5,.2,9,.8,0),backrest=mesh(2,.6,.2,0,.7,.36),seat=mesh(2,.2,.9,0,.5,0);
  assert.throws(()=>settleCouchPillow(pillow,{backrest,supports:[seat]}),RangeError);
  assert.throws(()=>settleCouchPillow(pillow,{backrest,supports:[],gap:-1}),TypeError);
});

test('grey cushion stands in the white cushion orientation without entering the backrest',()=>{
  const pillow=mesh(.48,.48,.23,.45,.81,.15);
  pillow.rotation.z=.12;
  const backrest=mesh(2.35,.67,.27,0,.72,.36);
  const seats=[-.7,0,.7].map(x=>mesh(.7,.21,.71,x,.54,-.06));
  settleCouchPillow(pillow,{backrest,supports:seats});
  const fixed=bounds(pillow);
  assert.ok(Math.abs(fixed.min.y-bounds(seats[0]).max.y-.002)<1e-7);
  assert.ok(fixed.max.z<bounds(backrest).min.z);
  assert.ok(fixed.max.y-fixed.min.y>fixed.max.z-fixed.min.z);
});
