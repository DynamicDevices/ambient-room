// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {BAY_CORNER,makeBayCorner} from '../public/room-bay-corner.js';

test('soft oatmeal rug and both pets share a movable central floor area',()=>{
  const corner=makeBayCorner();
  try{
    assert.deepEqual(corner.root.position.toArray(),BAY_CORNER.position);
    assert.ok(Math.abs(corner.root.position.x)<.3 && corner.root.position.z>-.8 && corner.root.position.z<0);
    assert.equal(corner.panda.root.parent,corner.resting);assert.equal(corner.riley.root.parent,corner.resting);
    assert.equal(corner.resting.parent,corner.root);
    assert.deepEqual(corner.race.root.position.toArray(),[.1,0,-.7],'track alone moves toward the bay windows');
    assert.equal(corner.panda.root.visible,false);assert.equal(corner.riley.root.visible,false);
    assert.equal(corner.rug.getObjectByName('rugShagPile').count,1800);
    assert.equal(corner.rug.getObjectByName('rugShagPile').geometry.type,'SphereGeometry','rounded fibres, not sharp spikes');
    assert.ok(BAY_CORNER.rug.depth/BAY_CORNER.rug.width>1.7,'long rectangular rug');
    assert.ok(BAY_CORNER.rug.depth>=2.7 && BAY_CORNER.rug.width>=1.5,'fills the central floor');
    assert.ok(BAY_CORNER.panda[2]<-.45 && BAY_CORNER.riley[2]<-.9,'pets at the bay-facing end, not the middle');
    assert.ok(BAY_CORNER.panda[0]<-.25 && BAY_CORNER.riley[0]<.1,'pets together toward the left corner');
    corner.root.updateMatrixWorld(true);
    const rug=new THREE.Box3().setFromObject(corner.rug);
    assert.ok(rug.min.y>=0 && rug.max.y<.045,'soft low pile, not spikes or a fold');
    assert.ok(rug.min.z>-1.6 && rug.max.z>.1,'central floor, not tucked into the bay');
    // The rug must stay inside the angled bay footprint, clear of the radiator.
    for(const x of [rug.min.x,rug.max.x])for(const z of [rug.min.z,rug.max.z]){
      const limit=z< -2.05?1.45+(z+2.05)*(.5/.6):2.25;
      assert.ok(Math.abs(x)<limit);assert.ok(z> -2.4);
    }
    corner.panda.setPresence('present');corner.riley.setPresence('present');
    for(let i=0;i<=600;i++){
      corner.panda.animate(i/10);corner.riley.animate(i/10);
      for(const pet of [corner.panda,corner.riley]){
        const bounds=new THREE.Box3().setFromObject(pet.root);
        assert.ok(bounds.min.x>=rug.min.x && bounds.max.x<=rug.max.x,`pet stays on rug x at ${i/10}`);
        assert.ok(bounds.min.z>=rug.min.z && bounds.max.z<=rug.max.z,`pet stays on rug z at ${i/10}`);
        assert.ok(bounds.min.y>=.025,'pet above rug backing');
      }
    }
    const before=corner.panda.root.getWorldPosition(new THREE.Vector3());corner.root.position.x+=.1;
    const after=corner.panda.root.getWorldPosition(new THREE.Vector3());assert.ok(Math.abs(after.x-before.x-.1)<1e-8);
  }finally{corner.dispose();}
});
