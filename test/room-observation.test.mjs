import test from 'node:test';
import assert from 'node:assert/strict';
import {observedRoom,roomObservationLabel} from '../public/room-observation.js';
import {LIVE_ROOM_CHANNELS} from '../public/room-contract.js';
import {applyCheerLights} from '../public/room-cheerlights.js';

test('observation has no preview defaults, including missing modes and daylight',()=>{
  const state=observedRoom();
  assert.equal(state.source,'observation');
  assert.equal(Object.keys(state.records).length,Object.keys(LIVE_ROOM_CHANNELS).length);
  for(const record of Object.values(state.records))assert.equal(record.value,'unknown');
  assert.equal(state.wardrobe.door,'unknown');
  assert.equal(state.outside.time,'unknown');
  assert.match(roomObservationLabel(state),/disconnected/);
});

test('fresh readings retain units, progress and honest source labels',()=>{
  const state=observedRoom({connected:true,channels:{
    'lights.small':{channel:'lights.small',value:'on',source:'ha',fresh:true},
    'printers.a1':{channel:'printers.a1',value:'printing',progress:43,fresh:true},
    'heating.temperature':{channel:'heating.temperature',value:19.5,unit:'C',fresh:true},
    'panda.presence':{channel:'panda.presence',value:'present',source:'manual-helper',fresh:true},
  }});
  assert.equal(state.lights.small,'on');
  assert.equal(state.records['printers.a1'].progress,43);
  assert.equal(state.records['heating.temperature'].unit,'C');
  assert.equal(state.panda.presence,'present');
  assert.match(roomObservationLabel(state),/4\/18 known/);
  assert.match(roomObservationLabel(state),/manual HA helpers/);
});

test('expiry and disconnect discard stale progress, temperature and colour',()=>{
  const channels={
    'printers.a1':{value:'printing',progress:50,fresh:false},
    'heating.temperature':{value:21,unit:'C',fresh:false},
    'cheerlights.color':{value:'#ff0000',fresh:false},
  };
  for(const connected of [true,false]){
    const state=observedRoom({connected,channels});
    for(const channel of Object.keys(channels)){
      assert.equal(state.records[channel].value,'unknown');
      assert.equal(state.records[channel].progress,undefined);
      assert.equal(state.records[channel].unit,undefined);
    }
  }
});

test('unavailable remains distinct from off and from unknown',()=>{
  const state=observedRoom({connected:true,channels:{
    'lights.tall':{channel:'lights.tall',value:'unavailable',fresh:true},
    'lights.small':{channel:'lights.small',value:'off',fresh:true},
  }});
  assert.equal(state.lights.tall,'unavailable');
  assert.equal(state.lights.small,'off');
  assert.match(roomObservationLabel(state),/Unavailable: lights.tall/);
});

test('one validated observation colours all three targets; missing colour extinguishes them',()=>{
  const targets=Array.from({length:3},()=>{
    const color=()=>({value:null,set(value){this.value=value;}});
    return {material:{color:color(),emissive:color(),emissiveIntensity:0},light:{color:color(),intensity:0}};
  });
  applyCheerLights(targets,'#00ff80',.8);
  for(const target of targets){
    assert.equal(target.material.emissive.value,'#00ff80');
    assert.equal(target.material.emissiveIntensity,.8);
    assert.equal(target.light.intensity,.8*.35);
  }
  for(const missing of [null,'unknown','unavailable','invalid']){
    applyCheerLights(targets,missing,.8);
    for(const target of targets){assert.equal(target.material.emissiveIntensity,0);assert.equal(target.light.intensity,0);}
  }
});
