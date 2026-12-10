// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {createCanvas} from '@napi-rs/canvas';
import {ROOM_LOOP_SECONDS,ROOM_LOOP_FPS,roomLoopTime} from '../public/room-animation.js';
import {makePanda} from '../public/room-panda.js';
import {makeRiley} from '../public/room-riley.js';
import {makeScalextric,racePose} from '../public/room-scalextric.js';
import {makePrinterActivity,makeHeatingIndicator,makeBayWeather} from '../public/room-instruments.js';

const canvasFactory=()=>createCanvas(640,360);
function pose(root){
  const rows=[];root.traverse(object=>rows.push([object.name,object.visible,object.position.toArray(),object.quaternion.toArray(),object.scale.toArray()]));
  return rows;
}
function periodic(instance,extra=()=>[]){
  for(const time of [0,.05,1.25,5.3,15.95]){
    instance.animate(time);const before=[pose(instance.root),extra()];
    instance.animate(time+ROOM_LOOP_SECONDS);assert.deepEqual([pose(instance.root),extra()],before);
  }
}

test('bounded animation period preserves continuous time without visible frame quantization',()=>{
  assert.equal(ROOM_LOOP_SECONDS,16);assert.equal(ROOM_LOOP_FPS,20);
  assert.equal(roomLoopTime(16),0);assert.equal(roomLoopTime(32.125),.125);
  assert.notEqual(roomLoopTime(.001),roomLoopTime(.002));
  for(const value of [-1,NaN,Infinity,'1',null])assert.throws(()=>roomLoopTime(value));
});

test('Panda and Riley repeat poses exactly while retaining their characteristic movements',()=>{
  for(const pet of [makePanda(),makeRiley()]){
    try{pet.setPresence('present');periodic(pet);pet.animate(0);const initial=pose(pet.root);
      pet.animate(1.25);assert.notDeepEqual(pose(pet.root),initial);
    }finally{pet.dispose();}
  }
});

test('cars loop geometry without resetting their forward-going lap counts',()=>{
  const track=makeScalextric();
  try{
    track.setMode('on');periodic(track);
    for(const lane of ['red','blue']){
      const {laps:start,...first}=racePose(.125,lane),{laps:end,...next}=racePose(16.125,lane);
      assert.deepEqual(next,first);assert.equal(end-start,2);
    }
  }finally{track.dispose();}
});

test('printer heads, both kinds of rain and heating wisps share the same seamless period',()=>{
  const head=new THREE.Object3D(),material=new THREE.MeshStandardMaterial();
  const printer=makePrinterActivity({name:'A1 Mini',head,canvasFactory}),heating=makeHeatingIndicator(material,{canvasFactory}),weather=makeBayWeather(1.9);
  try{
    printer.setRecord({value:'printing',progress:43});periodic(printer,()=>head.position.toArray());
    heating.setRecords({value:'on'},{value:20.5,unit:'C'});periodic(heating);
    for(const value of ['rain','storm']){weather.setWeather(value);periodic(weather);}
  }finally{printer.dispose();heating.dispose();weather.dispose();material.dispose();}
});
