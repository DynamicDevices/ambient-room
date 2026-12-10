// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {makeScalextric,racePose,sampleRaceLane,RACE_LANES} from '../public/room-scalextric.js';
import {makeBayCorner} from '../public/room-bay-corner.js';
import {createPreviewState,setPreviewValue} from '../public/room-state.js';

test('red and blue stay in separate continuous lanes and trade the lead',()=>{
  let redAhead=false,blueAhead=false;
  for(const [lane,radius] of Object.entries(RACE_LANES)){
    const start=sampleRaceLane(0,radius),end=sampleRaceLane(1,radius);
    assert.deepEqual(start,end);
    let previous=racePose(0,lane).laps;
    for(let i=1;i<=1200;i++){
      const pose=racePose(i/10,lane);
      assert.ok(pose.laps>previous);previous=pose.laps;
      assert.ok(Math.abs(pose.x)<=radius+1e-8 && Math.abs(pose.z)<=.4+radius+1e-8);
      // Distance to the relevant straight or end-centre equals the lane radius.
      const distance=Math.abs(pose.z)<=.4?Math.abs(pose.x):Math.hypot(pose.x,Math.abs(pose.z)-.4);
      assert.ok(Math.abs(distance-radius)<1e-8);
      const next=racePose(i/10+.001,lane);
      const direction=new THREE.Vector2(Math.sin(pose.yaw),Math.cos(pose.yaw));
      assert.ok(direction.dot(new THREE.Vector2(next.x-pose.x,next.z-pose.z))>0);
      const diff=racePose(i/10,'red').laps-racePose(i/10,'blue').laps;
      redAhead ||= diff>0;blueAhead ||= diff<0;
    }
  }
  assert.ok(redAhead && blueAhead);
  assert.throws(()=>racePose(NaN,'red'));assert.throws(()=>racePose(1,'green'));assert.throws(()=>racePose(-1,'red'));
});

test('original two-lane oval has red and blue cars and defaults off',()=>{
  const race=makeScalextric();
  try{
    assert.equal(race.root.visible,false);
    assert.equal(race.cars.red.getObjectByName('carBody').material.color.getHexString(),'d74943');
    assert.equal(race.cars.blue.getObjectByName('carBody').material.color.getHexString(),'377bc8');
    race.setMode('on');race.animate(3);
    assert.notDeepEqual(race.cars.red.position.toArray(),race.cars.blue.position.toArray());
    const bounds=new THREE.Box3().setFromObject(race.root);
    assert.ok(bounds.min.y>=0 && bounds.max.y<.13);
    assert.ok(bounds.min.x>-.66 && bounds.max.x<.66 && bounds.min.z>-.775 && bounds.max.z<.775);
    race.setMode('off');assert.equal(race.root.visible,false);
    assert.throws(()=>race.setMode('maybe'));
  }finally{race.dispose();}
});

test('race replaces rug without changing stored pet presence; switching off restores it',()=>{
  const corner=makeBayCorner();
  try{
    corner.panda.setPresence('present');corner.riley.setPresence('present');
    corner.setRaceMode('on');assert.equal(corner.resting.visible,false);assert.equal(corner.race.root.visible,true);
    corner.animate(8);assert.ok(corner.race.cars.red.userData.laps>0);
    assert.equal(corner.panda.root.userData.presence,'present');
    assert.equal(corner.riley.root.userData.presence,'present');
    corner.setRaceMode('off');assert.equal(corner.resting.visible,true);assert.equal(corner.race.root.visible,false);
    assert.equal(corner.panda.root.visible,true);assert.equal(corner.riley.root.visible,true);
    const initial=createPreviewState(),updated=setPreviewValue(initial,'scalextric.mode','on');
    assert.equal(initial.scalextric.mode,'off');assert.equal(updated.scalextric.mode,'on');assert.deepEqual(updated.printers,initial.printers);
  }finally{corner.dispose();}
});
