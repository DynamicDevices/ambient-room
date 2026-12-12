// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {lampCaptureProfile,lampCaptureState} from '../public/room-capture.js';
import {createPreviewState,setPreviewValue} from '../public/room-state.js';

test('lamp capture preserves broadcast dimensions and increases offline sampling',()=>{
  assert.deepEqual(lampCaptureProfile(),{width:2560,height:1440,faceSize:1024,exposure:1.05});
  assert.deepEqual(lampCaptureProfile(true),{width:1280,height:720,faceSize:128,exposure:1.05});
  assert.throws(()=>lampCaptureProfile('full'));
});

test('capture lighting is warm, deterministic and separate from interactive defaults',()=>{
  const interactive=createPreviewState(),capture=lampCaptureState();
  assert.equal(interactive.lights.ceiling,'on');assert.equal(capture.lights.ceiling,'off');
  // Alex subsequently requested Christmas enabled by default, including the
  // preview inherited by this artistic capture. It is not a live observation.
  assert.equal(interactive.christmas.mode,'on');
  for(const name of ['on','off','unknown','unavailable']){
    const state=setPreviewValue(capture,'lights.tall',name);
    assert.equal(state.lights.tall,name);assert.equal(state.lights.ceiling,'off');
    assert.equal(state.christmas.mode,'on');assert.equal(state.scalextric.mode,'off');
    assert.equal(state.panda.presence,'unknown');assert.equal(state.riley.presence,'unknown');
  }
  capture.lights.small='off';assert.equal(lampCaptureState().lights.small,'on');
});
