// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {monitorFixture} from '../scripts/room-monitor-fixtures.mjs';
import {lightInteractionCases,FIXTURE_LIGHTS} from '../scripts/room-light-fixtures.mjs';

test('baseline preserves original sampling context; new fixtures change lights and phase',()=>{
  const expected=lightInteractionCases('pets',0).rows.find(row=>row.mask===0).values.map(row=>row.channel==='monitors.soldering'?{...row,value:'music'}:row);
  assert.deepEqual(monitorFixture().values,expected);
  for(const [profile,seconds,mask]of[['lit',4,15],['race',9.75,10]]){
    const fixture=monitorFixture(profile),values=Object.fromEntries(fixture.values.map(row=>[row.channel,row.value]));
    assert.equal(fixture.seconds,seconds);assert.equal(values['monitors.soldering'],'music');
    assert.equal(fixture.values.length,18);
    FIXTURE_LIGHTS.forEach((channel,index)=>assert.equal(values[channel],mask&(1<<index)?'on':'off'));
    assert.equal(values['scalextric.mode'],profile==='race'?'on':'off');
  }
});

test('fixtures refuse arbitrary context and return independent values',()=>{
  for(const value of ['__proto__','constructor','https://example.com',null,{}])assert.throws(()=>monitorFixture(value));
  const fixture=monitorFixture('lit');fixture.values[0].value='unknown';
  assert.equal(monitorFixture('lit').values[0].value,'on');
});
