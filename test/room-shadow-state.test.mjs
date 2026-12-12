// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {observedRoom} from '../public/room-observation.js';
import {roomShadowStateKey} from '../public/room-shadow-state.js';
import {originalRoomFixture} from '../scripts/room-export-fixtures.mjs';
const still={'panda.presence':'absent','riley.presence':'absent','scalextric.mode':'off',
  'printers.a1':'idle','printers.h2c':'idle','heating.demand':'off','outside.time':'day','outside.weather':'clear'};
function state(overrides={},observedAt='2026-12-11T00:00:00.000Z'){
  return observedRoom({connected:true,channels:Object.fromEntries(originalRoomFixture('pets').map(row=>{
    const record={...row,value:overrides[row.channel]??still[row.channel]??row.value,channel:row.channel,fresh:true,observed_at:observedAt};
    return [row.channel,record];
  }))});
}
test('unchanged semantic observations reuse shadows despite time, refresh timestamps and tree twinkle',()=>{
  const first=roomShadowStateKey(state(),0,[0,0]);
  assert.equal(first,roomShadowStateKey(state({},'2026-12-11T00:00:10.000Z'),10,[0,0]));
  assert.equal(state().christmas.mode,'on');
});
test('every effective channel and auxiliary value can invalidate the conservative key',()=>{
  const original=state(),before=roomShadowStateKey(original,0,[0,0]);
  for(const channel of Object.keys(original.records)){
    const changed=structuredClone(original);changed.records[channel].value='unknown';
    assert.notEqual(before,roomShadowStateKey(changed,0,[0,0]),channel);
  }
  for(const [channel,field,value] of [['printers.a1','progress',75],['heating.temperature','unit','F']]){
    const changed=structuredClone(original);changed.records[channel][field]=value;
    assert.notEqual(before,roomShadowStateKey(changed,0,[0,0]));
  }
  const disconnected=observedRoom({connected:false,channels:original.records});
  assert.notEqual(before,roomShadowStateKey(disconnected,0,[0,0]));
});
test('moving pets, cars, printers and conservative effect states require fresh shadows each phase',()=>{
  for(const [channel,value] of [['panda.presence','present'],['riley.presence','present'],['scalextric.mode','on'],
    ['printers.a1','printing'],['printers.h2c','printing'],['heating.demand','on'],['outside.weather','rain'],['outside.weather','storm'],['outside.time','night']]){
    const moving=state({[channel]:value});
    assert.notEqual(roomShadowStateKey(moving,0,[0,0]),roomShadowStateKey(moving,.05,[0,0]),channel);
  }
});
test('unknown wardrobe observation binds the actual held hinges; malformed contexts are refused',()=>{
  const unknown=state({'wardrobe.door':'unknown'});
  assert.notEqual(roomShadowStateKey(unknown,0,[0,0]),roomShadowStateKey(unknown,0,[-1.35,1.35]));
  for(const pose of [[],[0],[NaN,0],[0,Infinity]])assert.throws(()=>roomShadowStateKey(unknown,0,pose));
  for(const seconds of [-1,NaN,Infinity])assert.throws(()=>roomShadowStateKey(unknown,seconds,[0,0]));
  assert.throws(()=>roomShadowStateKey({},0,[0,0]));
  delete unknown.records['lights.tall'];assert.throws(()=>roomShadowStateKey(unknown,0,[0,0]));
});
