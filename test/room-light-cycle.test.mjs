// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {newLightCycle,validateLightCycle,validateCaptureAdvance,sha} from '../scripts/room-light-cycle.mjs';

const expected=()=>newLightCycle('pets','a'.repeat(64),{renderer:'synthetic native test renderer'});
const phase=(index,complete=true)=>({index,seconds:index/20,directory:`joint-light-p${index}`,
  capture_sha256:'b'.repeat(64),captured:complete?40:12,complete});

test('capture catalog preserves an exact320-phase cycle, not a few-pose replacement',()=>{
  const initial=expected(),catalog=structuredClone(initial);
  catalog.phases=[phase(0),phase(25),phase(26)];
  assert.equal(validateLightCycle(catalog,initial).complete,false);
  catalog.phases=Array.from({length:320},(_,index)=>phase(index));catalog.complete=true;
  assert.equal(validateLightCycle(catalog,initial).complete,true);
  catalog.phases.pop();assert.throws(()=>validateLightCycle(catalog,initial));
  assert.equal(initial.phases.length,0);
});

test('resume refuses different source, backend and fixture design',()=>{
  for(const key of ['scene_sha256','graphics','design_sha256','case','fps','period']){
    const initial=expected(),catalog=structuredClone(initial);
    catalog[key]='changed';assert.throws(()=>validateLightCycle(catalog,initial));
  }
});

test('phase metadata refuses traversal, duplicate indices and off-grid time',()=>{
  for(const mutation of [row=>row.index=-1,row=>row.index=true,row=>row.index=320,
    row=>row.seconds=.001,row=>row.directory='../private',row=>row.capture_sha256='x',
    row=>row.captured=41,row=>row.captured=true,row=>row.complete='true',row=>row.extra=1]){
    const initial=expected(),catalog=structuredClone(initial);catalog.phases=[phase(0)];
    mutation(catalog.phases[0]);assert.throws(()=>validateLightCycle(catalog,initial));
  }
  const initial=expected();
  for(const rows of [[phase(0),phase(0)],[phase(1),phase(0)]]){
    const catalog=structuredClone(initial);catalog.phases=rows;assert.throws(()=>validateLightCycle(catalog,initial));
  }
});

test('one partial phase is saved honestly and cannot be called complete',()=>{
  const initial=expected(),catalog=structuredClone(initial);
  catalog.phases=[phase(0),phase(1,false)];assert.equal(validateLightCycle(catalog,initial).complete,false);
  catalog.phases.push(phase(2,false));assert.throws(()=>validateLightCycle(catalog,initial));
  catalog.phases=[phase(0)];catalog.phases[0].captured=39;
  assert.throws(()=>validateLightCycle(catalog,initial));
});

test('a phase checkpoint ahead of its index may advance only the exact old prefix',()=>{
  const before={complete:false,context:'same synthetic room',completed:[{index:0,sha256:'old'}]};
  const record={...phase(0,false),captured:1,capture_sha256:sha(JSON.stringify(before))};
  assert.equal(validateCaptureAdvance(record,Buffer.from(JSON.stringify(before))),false);
  const after={...before,completed:[...before.completed,{index:1,sha256:'new'}]};
  assert.equal(validateCaptureAdvance(record,Buffer.from(JSON.stringify(after))),true);
  for(const mutate of [value=>value.context='different',value=>value.completed[0].sha256='changed',
    value=>value.completed[1].index=3,value=>value.complete=true,value=>value.completed=[]]){
    const changed=structuredClone(after);mutate(changed);
    assert.throws(()=>validateCaptureAdvance(record,Buffer.from(JSON.stringify(changed))));
  }
  assert.throws(()=>validateCaptureAdvance({...record,complete:true},Buffer.from(JSON.stringify(after))));
});
