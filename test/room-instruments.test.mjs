// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {createCanvas} from '@napi-rs/canvas';
import {makeMonitorDisplay,makePrinterActivity,makeHeatingIndicator,makeBayWeather} from '../public/room-instruments.js';
import {playerSnapshot} from '../public/room-player-display.js';
const canvasFactory=()=>createCanvas(640,360);

test('all safe monitor presets differ; unknown/unavailable are visible and arbitrary content is rejected',()=>{
  const material=new THREE.MeshStandardMaterial(),prior=material.map;
  const monitor=makeMonitorDisplay(material,{canvasFactory}),images=new Set();
  try{
    for(const preset of ['off','project','code','printing','music','unknown','unavailable']){
      monitor.setPreset(preset);assert.equal(material.userData.preset,preset);
      images.add(material.map.image.toBuffer('image/png').toString('base64'));
      assert.equal(material.emissiveIntensity,preset==='off'?0:.55);
    }
    assert.equal(images.size,7);
    for(const invalid of ['https://example.com','<script>','real desktop',null])assert.throws(()=>monitor.setPreset(invalid));
  }finally{monitor.dispose();assert.equal(material.map,prior);material.dispose();}
});

test('player only updates its selected preset, avoids duplicate textures and restores after another preset',()=>{
  const material=new THREE.MeshStandardMaterial(),monitor=makeMonitorDisplay(material,{canvasFactory});
  const snapshot=playerSnapshot({playlist:[{id:'actual',title:'Actual source',durationSeconds:30}],positionSeconds:2,playing:true});
  try{
    assert.equal(monitor.setPlayback(snapshot),false);
    monitor.setPreset('music');assert.equal(monitor.setPlayback(snapshot),true);
    const bytes=material.map.image.toBuffer('image/png');
    assert.equal(monitor.setPlayback(snapshot),false);
    monitor.setPreset('code');assert.equal(monitor.setPlayback(snapshot),false);
    monitor.setPreset('music');assert.equal(monitor.setPlayback(snapshot),true);
    assert.deepEqual(material.map.image.toBuffer('image/png'),bytes);
  }finally{monitor.dispose();material.dispose();}
});

test('printers animate independently, pause stops motion, unknown drops progress and print object',()=>{
  const headA=new THREE.Object3D(),headH=new THREE.Object3D();headH.position.set(.1,.2,.3);
  const a=makePrinterActivity({name:'A1 Mini',head:headA,canvasFactory});
  const h=makePrinterActivity({name:'H2C',head:headH,canvasFactory});
  try{
    a.setRecord({value:'printing',progress:40});h.setRecord({value:'idle'});
    a.animate(1);h.animate(1);assert.notEqual(headA.position.x,0);assert.equal(headH.position.x,.1);
    assert.equal(a.model.visible,true);assert.equal(h.model.visible,false);assert.equal(a.root.userData.progress,40);
    a.setRecord({value:'paused',progress:40});a.animate(2);assert.equal(headA.position.x,0);assert.equal(a.model.visible,true);
    h.setRecord({value:'printing'});h.animate(1);assert.notEqual(headH.position.x,.1);assert.equal(h.model.visible,false);
    for(const value of ['unknown','unavailable','fault','idle']){
      a.setRecord({value,progress:99});assert.equal(a.model.visible,false);assert.equal(a.bar.visible,false);
      assert.equal(a.root.userData.progress,null);assert.equal(a.root.userData.state,value);
    }
    for(const progress of [NaN,Infinity,-1,101]){a.setRecord({value:'printing',progress});assert.equal(a.model.visible,false);}
    a.setRecord({value:'complete',progress:100});assert.equal(a.model.scale.y,.1);
    a.setRecord({value:'printing',progress:50,fresh:false});assert.equal(a.root.userData.state,'unknown');assert.equal(a.bar.visible,false);
    assert.throws(()=>a.animate(NaN));
  }finally{a.dispose();h.dispose();}
});

test('heating demand alone animates heat; temperature without demand does not imply heating',()=>{
  const material=new THREE.MeshStandardMaterial();const heating=makeHeatingIndicator(material,{canvasFactory});
  try{
    heating.setRecords({value:'off'},{value:23,unit:'C'});assert.equal(heating.wisps.some(wisp=>wisp.visible),false);
    assert.equal(heating.root.userData.temperature,23);
    const label=heating.root.children.find(child=>child.userData.text);
    assert.equal(label.userData.text,'23.0°C');
    assert.equal(label.material.map.image.width,512);
    assert.equal(label.material.map.image.height,128);
    assert.equal(label.material.toneMapped,false);
    heating.setRecords({value:'off'});assert.equal(label.userData.text,'HEAT OFF');
    heating.setRecords({value:'unknown'});assert.equal(label.userData.text,'HEAT ?');
    heating.setRecords({value:'unavailable'});assert.equal(label.userData.text,'NO DATA');
    heating.setRecords({value:'on'},{value:68,unit:'F'});heating.animate(1);
    assert.equal(heating.wisps.every(wisp=>wisp.visible),true);assert.ok(material.emissiveIntensity>0);
    heating.setRecords({value:'unavailable'},{value:20,unit:'C',fresh:false});
    assert.equal(heating.wisps.some(wisp=>wisp.visible),false);assert.equal(heating.root.userData.temperature,null);
    for(const temperature of [{value:NaN,unit:'C'},{value:20,unit:'K'},{value:'20',unit:'C'}]){
      heating.setRecords({value:'unknown'},temperature);assert.equal(heating.root.userData.temperature,null);
    }
    assert.equal(material.emissiveIntensity,0);
  }finally{heating.dispose();material.dispose();}
});

test('weather has bounded geometry, rain motion and honest unknown/unavailable without fabricated rain',()=>{
  const weather=makeBayWeather(1.9);
  try{
    assert.equal(weather.rain.length,24);assert.equal(weather.clouds.length,3);
    assert.equal(weather.root.userData.exterior,'stylised model, not a camera feed');
    const sky=weather.root.getObjectByName('modelExteriorSky');
    assert.ok(weather.rain.every(drop=>drop.position.z>sky.position.z));
    weather.setTime('day');const day=sky.material.color.getHex();
    weather.setTime('night');assert.notEqual(sky.material.color.getHex(),day);
    for(const value of ['clear','unknown','unavailable','snow']){
      weather.setWeather(value);assert.equal(weather.rain.some(drop=>drop.visible),false);
    }
    weather.setWeather('rain');assert.equal(weather.rain.every(drop=>drop.visible),true);
    weather.animate(1);const y=weather.rain[0].position.y;weather.animate(1.1);assert.notEqual(weather.rain[0].position.y,y);
    weather.setWeather('cloud');assert.equal(weather.rain.some(drop=>drop.visible),false);assert.equal(weather.clouds.every(cloud=>cloud.visible),true);
    weather.setWeather('storm');weather.animate(2);
    for(const drop of weather.rain)assert.ok(drop.position.y>=.72&&drop.position.y<=2.27);
    assert.throws(()=>weather.animate(Infinity));assert.throws(()=>makeBayWeather(100));
  }finally{weather.dispose();}
});

test('decorative headlights require known night, stay inside the bay, loop and clear on unknown',()=>{
  const weather=makeBayWeather(1.9);
  try{
    assert.equal(weather.headlights.userData.source,'decorative');
    for(const value of ['day','dusk','unknown','unavailable','invalid']){
      weather.setTime(value);weather.animate(12.5);assert.equal(weather.headlights.visible,false);
    }
    weather.setTime('night');weather.animate(12.5);assert.equal(weather.headlights.visible,true);
    const point=weather.headlights.position.clone(),opacity=weather.headlights.children[0].material.opacity;
    assert.ok(opacity>0&&opacity<=.28);
    weather.animate(28.5);assert.ok(point.equals(weather.headlights.position));
    assert.equal(weather.headlights.children[0].material.opacity,opacity);
    for(const seconds of [0,5,11,14,15.9]){weather.animate(seconds);assert.equal(weather.headlights.visible,false);}
    weather.animate(12.5);weather.setTime('unavailable');
    assert.equal(weather.headlights.visible,false);assert.equal(weather.headlights.children[0].material.opacity,0);
  }finally{weather.dispose();}
});

test('warm completion glow requires confirmed complete progress and disappears with stale data',()=>{
  const printer=makePrinterActivity({name:'A1 Mini',canvasFactory});
  try{
    printer.setRecord({value:'complete',progress:100});assert.equal(printer.model.material.emissiveIntensity,.18);
    for(const record of [{value:'printing',progress:100},{value:'complete',progress:99},
      {value:'complete',progress:100,fresh:false},{value:'unknown'},{value:'unavailable'}]){
      printer.setRecord(record);assert.equal(printer.model.material.emissiveIntensity,0);
    }
  }finally{printer.dispose();}
});
