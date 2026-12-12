// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import * as THREE from 'three';

export function makeGuestWall(material) {
  // One coplanar interior surface, not a shallow box joined to a plane.
  // Its outward face stays culled for the dollhouse view.
  const wall=new THREE.Mesh(new THREE.PlaneGeometry(4.5,2.65),material);
  wall.name='guestCouchWall';wall.position.set(0,1.325,2.4);
  wall.rotation.y=Math.PI;wall.receiveShadow=true;
  return wall;
}

// Approximate geometry: the doorway belongs on the working-couch wall,
// around the corner from the guest-couch wall, not on that wall itself.
export function makeRoomEntryWall({wall,trim,metal,inset}) {
  const root=new THREE.Group();root.name='roomEntryWall';
  root.position.set(2.25,0,1.85);root.rotation.y=Math.PI/2;
  function box(name,w,h,d,x,y,z,material) {
    const mesh=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),material);
    mesh.name=name;mesh.position.set(x,y,z);
    mesh.castShadow=true;mesh.receiveShadow=true;root.add(mesh);return mesh;
  }
  // The actual wall and skirting both stop at the doorway. Local +X is
  // towards the bay; local -Z faces into the room after the quarter-turn.
  box('entryWallBaySide',3.45,2.65,.12,2.175,1.325,0,wall);
  box('entryWallCornerSide',.10,2.65,.12,-.50,1.325,0,wall);
  box('entryWallHeader',.90,.53,.12,0,2.385,0,wall);
  box('entrySkirtingBaySide',3.45,.13,.045,2.175,.09,-.07,trim);
  box('entrySkirtingCornerSide',.10,.13,.045,-.50,.09,-.07,trim);
  box('roomDoor',.90,2.12,.06,0,1.06,-.05,trim);
  for(const x of [-.45,.45])box('roomDoorJamb',.065,2.185,.09,x,1.0925,-.10,trim);
  box('roomDoorLintel',.965,.065,.09,0,2.1525,-.10,trim);
  for(const yy of [.62,1.57])box('roomDoorInset',.66,.65,.025,0,yy,-.10,inset);
  const handle=new THREE.Mesh(new THREE.SphereGeometry(.035,16,12),metal);
  handle.name='roomDoorHandle';handle.position.set(-.33,1.03,-.14);
  handle.castShadow=true;root.add(handle);
  return root;
}
