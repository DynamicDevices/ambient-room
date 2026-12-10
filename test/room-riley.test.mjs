// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {makeRiley} from '../public/room-riley.js';
import {createPreviewState,setPreviewValue} from '../public/room-state.js';

test('Riley has original white/tabby markings and requires explicit presence',()=>{
  const riley=makeRiley();
  try{
    assert.equal(riley.root.visible,false);assert.equal(riley.root.userData.presence,'unknown');
    for(const name of ['rileyWhiteFace','rileyForeheadPatch','rileyBackStripe','rileyEar','rileyPinkNose','rileyBell'])assert.ok(riley.root.getObjectByName(name));
    riley.setPresence('present');assert.equal(riley.root.visible,true);
    const rotations=[],eyes=[];
    for(let i=0;i<600;i++){
      riley.animate(i/10);
      const bounds=new THREE.Box3().setFromObject(riley.root);
      assert.ok(bounds.min.y>=0 && bounds.max.y<.6);
      assert.ok(bounds.min.x>.26 && bounds.max.x<1.58);
      assert.ok(bounds.min.z>-.825 && bounds.max.z<.2);
      rotations.push(riley.root.getObjectByName('rileyTail').rotation.y);
      eyes.push(riley.root.getObjectByName('rileyEye').scale.y);
    }
    assert.ok(Math.max(...rotations)-Math.min(...rotations)>.18);
    assert.ok(Math.min(...eyes)<.01 && Math.max(...eyes)===.022);
    for(const value of ['absent','unknown']){
      riley.setPresence(value);riley.animate(4);assert.equal(riley.root.visible,false);
      assert.equal(riley.root.getObjectByName('rileyTail').rotation.y,0);
    }
    assert.throws(()=>riley.setPresence('detected'));assert.throws(()=>riley.animate(NaN));
    const initial=createPreviewState(),updated=setPreviewValue(initial,'riley.presence','present');
    assert.equal(initial.riley.presence,'unknown');assert.equal(updated.riley.presence,'present');
    assert.equal(updated.panda.presence,'unknown');
  }finally{riley.dispose();}
});
