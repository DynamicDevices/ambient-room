// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {exportCubeLightResponse,cubeLightCases} from '../scripts/export-lamp-cube-light-response.mjs';
import {lightInteractionCases} from '../scripts/room-light-fixtures.mjs';

test('cube response uses the existing complete28basis/12held-out design',()=>{
  const {rows}=lightInteractionCases('pets',1.25);
  assert.equal(rows.filter(row=>row.basis).length,28);
  assert.equal(rows.filter(row=>!row.basis).length,12);
  assert.equal(new Set(rows.map(row=>row.id)).size,40);
});

test('independent held-out status references retain every other scene value',()=>{
  const original=cubeLightCases(1.25);const references=cubeLightCases(1.25,{statusReferences:true});
  assert.equal(references.length,12);
  for(const row of references){
    assert.ok(!(row.mask&1));assert.equal(row.basis,false);
    const baseline=original.find(value=>value.id===row.reference_case);
    assert.deepEqual(row.values.map(value=>value.channel==='lights.tall'?{...value,value:'off'}:value),baseline.values);
    assert.equal(row.values.find(value=>value.channel==='lights.tall').value,row.status);
  }
});

test('unbound scenes and invalid phases fail before creating a capture',async()=>{
  await assert.rejects(exportCubeLightResponse('invalid'));
  for(const phase of [NaN,-1,16,'1.25'])await assert.rejects(exportCubeLightResponse('a'.repeat(64),phase));
});

test('already cancelled work fails before creating a capture or browser',async()=>{
  const controller=new AbortController();controller.abort();
  await assert.rejects(exportCubeLightResponse('a'.repeat(64),1.25,{signal:controller.signal}),{name:'AbortError'});
});
