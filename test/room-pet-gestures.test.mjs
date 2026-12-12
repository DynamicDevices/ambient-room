// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {roomLoopPulse} from '../public/room-animation.js';
import {makePanda} from '../public/room-panda.js';
import {makeRiley} from '../public/room-riley.js';

test('small gestures are smooth, deterministic and seamless within the shared period',()=>{
  for(const time of [0,5,8,16])assert.equal(roomLoopPulse(time,5,3),0);
  assert.equal(roomLoopPulse(6.5,5,3),1);assert.equal(roomLoopPulse(22.5,5,3),1);
  assert.ok(roomLoopPulse(5.001,5,3)<.00001);
  for(const args of [[0,15,2],[0,-1,2],[0,2,0],[NaN,2,3]])assert.throws(()=>roomLoopPulse(...args));
});

test('Panda settles with a tiny weight shift and head nod, then returns to rest',()=>{
  const panda=makePanda(),body=panda.root.getObjectByName('pandaBody'),head=panda.root.getObjectByName('pandaHead');
  try{
    panda.setPresence('present');panda.animate(6.5);
    assert.equal(body.position.y,.003);assert.equal(body.position.z,-.004);assert.equal(head.rotation.x,-.145);
    panda.animate(22.5);assert.equal(body.position.z,-.004);
    for(const state of ['absent','unknown']){
      panda.setPresence(state);panda.animate(6.5);
      assert.equal(panda.root.visible,false);assert.equal(body.position.length(),0);assert.equal(head.rotation.x,-.12);
    }
  }finally{panda.dispose();}
});

test('Riley stretches gently without moving the rug anchor; absence clears the pose',()=>{
  const riley=makeRiley(),body=riley.root.getObjectByName('rileyBody'),head=riley.root.getObjectByName('rileyHead');
  const anchor=riley.root.position.clone();
  try{
    riley.setPresence('present');riley.animate(10);
    assert.equal(body.scale.z,1.07);assert.equal(head.position.z,.19);assert.ok(riley.root.position.equals(anchor));
    riley.animate(26);assert.equal(body.scale.z,1.07);
    riley.animate(16);assert.equal(body.scale.z,1);assert.equal(head.position.z,.17);
    for(const state of ['absent','unknown']){
      riley.setPresence(state);riley.animate(10);
      assert.equal(body.scale.z,1);assert.equal(body.scale.y,1);assert.equal(head.position.z,.17);
      assert.equal(riley.root.visible,false);
    }
  }finally{riley.dispose();}
});
