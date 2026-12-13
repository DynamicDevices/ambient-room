// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import test from 'node:test';
import {withWardrobeFixture,consumeWardrobeFixtureOption} from './room-wardrobe-fixture.mjs';
import {monitorFixture} from './room-monitor-fixtures.mjs';

test('default fixture remains byte-identical; closed changes exactly one channel',()=>{
  const original=monitorFixture('baseline'),saved=JSON.stringify(original);
  const closed=monitorFixture('baseline',{wardrobePose:'closed'});
  assert.equal(closed.profile,original.profile);assert.equal(closed.seconds,original.seconds);
  assert.equal(closed.values.length,original.values.length);
  assert.deepEqual(closed.values.filter(row=>row.channel!=='wardrobe.door'),original.values.filter(row=>row.channel!=='wardrobe.door'));
  assert.equal(original.values.find(row=>row.channel==='wardrobe.door').value,'open');
  assert.equal(closed.values.find(row=>row.channel==='wardrobe.door').value,'closed');
  assert.equal(JSON.stringify(original),saved);
  assert.deepEqual(monitorFixture('baseline'),original,'No shared fixture mutation');
});

test('all profiles retain weather, music and printer records when wardrobe is explicit',()=>{
  for(const profile of ['baseline','lit','race']){
    const original=monitorFixture(profile),closed=monitorFixture(profile,{wardrobePose:'closed'});
    assert.deepEqual(closed.values.filter(row=>row.channel!=='wardrobe.door'),original.values.filter(row=>row.channel!=='wardrobe.door'));
  }
});

test('unknown pose, missing or duplicate wardrobe refuse',()=>{
  for(const pose of [true,{},'unknown','unavailable','',1])assert.throws(()=>withWardrobeFixture([{channel:'wardrobe.door',value:'open'}],pose));
  assert.throws(()=>withWardrobeFixture([],'closed'));
  assert.throws(()=>withWardrobeFixture([{channel:'wardrobe.door'},{channel:'wardrobe.door'}],'closed'));
});

test('CLI preserves all other positional/frozen-source options',()=>{
  const args=['clock','output','held','baseline','--scene-bundle','/frozen.js','--wardrobe','closed'];
  assert.equal(consumeWardrobeFixtureOption(args),'closed');
  assert.deepEqual(args,['clock','output','held','baseline','--scene-bundle','/frozen.js']);
  assert.equal(consumeWardrobeFixtureOption(args),null);
});

test('invalid or duplicate CLI option refuses before any capture',()=>{
  for(const args of [ ['a','b','--wardrobe'],['--wardrobe','closed','a','b'],
    ['a','b','--wardrobe','unknown'],['a','b','--wardrobe','closed','--wardrobe','open']]){
    const original=[...args];assert.throws(()=>consumeWardrobeFixtureOption(args));assert.deepEqual(args,original);
  }
});
