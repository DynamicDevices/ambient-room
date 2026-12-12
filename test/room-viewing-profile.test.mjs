// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {roomViewingProfile,bindRoomViewingProfile} from '../public/room-view-options.js';

class Control extends EventTarget{value='normal';disabled=false;}
test('late-night changes exposure and requests listening gain without cumulative dimming',()=>{
  const renderer={toneMappingExposure:1.32},control=new Control(),calls=[];
  const binding=bindRoomViewingProfile({renderer,control,music:{setListeningMode:value=>calls.push(value)}});
  try{
    assert.equal(control.value,'normal');assert.equal(control.disabled,false);assert.deepEqual(calls,[]);
    for(let i=0;i<3;i++){control.value='late-night';control.dispatchEvent(new Event('change'));assert.equal(renderer.toneMappingExposure,1.32*.73);}
    control.value='normal';control.dispatchEvent(new Event('change'));assert.equal(renderer.toneMappingExposure,1.32);
    assert.deepEqual(calls,['late-night','late-night','late-night','normal']);
    binding.dispose();control.value='late-night';control.dispatchEvent(new Event('change'));assert.equal(renderer.toneMappingExposure,1.32);
  }finally{binding.dispose();}
});
test('offline capture keeps its exact exposure and cannot select a viewing mood',()=>{
  const renderer={toneMappingExposure:1.1},control=new Control();let changes=0;
  const binding=bindRoomViewingProfile({renderer,control,music:{setListeningMode:()=>changes++},enabled:false});
  try{control.value='late-night';control.dispatchEvent(new Event('change'));assert.equal(control.disabled,true);assert.equal(renderer.toneMappingExposure,1.1);assert.equal(changes,0);}
  finally{binding.dispose();}
});
test('profiles are finite and unknown modes are rejected',()=>{
  assert.equal(roomViewingProfile('normal').audioGain,1);assert.equal(roomViewingProfile('late-night').audioGain,.65);
  assert.ok(Object.isFrozen(roomViewingProfile('late-night')));
  for(const name of ['off','unknown','__proto__',null])assert.throws(()=>roomViewingProfile(name));
});
