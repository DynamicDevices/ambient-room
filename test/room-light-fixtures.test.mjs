// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {originalRoomFixture} from '../scripts/room-export-fixtures.mjs';
import {lightInteractionCases,FIXTURE_LIGHTS} from '../scripts/room-light-fixtures.mjs';
import {roomSnapshot} from '../public/room-contract.js';

test('shared original fixtures retain all18 typed channels and fresh allocations',()=>{
  for(const mode of ['pets','race']){
    const active=originalRoomFixture(mode);
    assert.equal(active.length,18);assert.equal(new Set(active.map(row=>row.channel)).size,18);
    const now=Date.now();
    assert.ok(roomSnapshot({schema:1,records:active.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))},now));
    active[0].value='unknown';assert.equal(originalRoomFixture(mode)[0].value,'on');
    assert.equal(active.find(row=>row.channel==='scalextric.mode').value,mode==='race'?'on':'off');
  }
  assert.throws(()=>originalRoomFixture('household'));
});

test('joint diagnostic has all28 independent known/unknown basis terms and12 heldouts',()=>{
  for(const mode of ['pets','race']){
    const design=lightInteractionCases(mode);
    assert.equal(design.rows.length,40);
    assert.equal(new Set(design.rows.map(row=>row.id)).size,40);
    assert.equal(design.rows.filter(row=>row.basis).length,28);
    for(let lamp=0;lamp<4;lamp++){
      assert.ok(design.rows.some(row=>row.id===`lamp-${lamp}`));
      assert.ok(design.rows.some(row=>row.id===`unknown-lamp-${lamp}`));
      for(let rgb=0;rgb<3;rgb++)assert.ok(design.rows.some(row=>row.id===`cross-${lamp}-${rgb}`));
    }
    for(const row of design.rows){
      assert.equal(row.values.length,18);
      for(const [index,channel]of FIXTURE_LIGHTS.entries())assert.equal(row.values.find(value=>value.channel===channel).value,row.mask&(1<<index)?'on':'off');
      assert.equal(row.values.find(value=>value.channel==='cheerlights.color').value,row.color);
      assert.equal(row.values.find(value=>value.channel==='wardrobe.door').value,mode==='race'?'closed':'open');
      const now=Date.now();
      assert.ok(roomSnapshot({schema:1,records:row.values.map(value=>({...value,observed_at:new Date(now).toISOString(),expires_at:now+90000}))},now));
    }
  }
  assert.notEqual(lightInteractionCases('pets').seconds,lightInteractionCases('race').seconds);
});

test('phase selection changes only time, preserving every full lighting reference',()=>{
  for(const mode of ['pets','race']){
    const original=lightInteractionCases(mode),next=lightInteractionCases(mode,1.3);
    assert.equal(next.seconds,1.3);
    assert.deepEqual(next.active,original.active);
    assert.deepEqual(next.rows,original.rows);
    assert.equal(lightInteractionCases(mode,0).seconds,0);
    for(const invalid of [-1,16,Infinity,NaN,'1.3',null,true])assert.throws(()=>lightInteractionCases(mode,invalid));
  }
});
