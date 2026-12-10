// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {lightInteractionCases} from './room-light-fixtures.mjs';

export const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
export function newLightCycle(mode,sceneSha256,graphics){
  assert.match(sceneSha256,/^[a-f0-9]{64}$/);
  assert.equal(typeof graphics?.renderer,'string');
  return {schema:1,kind:'ambient-room-light-cycle-capture',synthetic_fixture:true,complete:false,
    case:mode,scene_sha256:sceneSha256,graphics,design_sha256:sha(JSON.stringify(lightInteractionCases(mode,0))),
    width:1920,height:1080,fps:20,period:16,phases:[]};
}
export function validateLightCycle(catalog,expected){
  assert.deepEqual({...catalog,complete:false,phases:[]},expected,'Cycle source/context/backend changed');
  assert.equal(typeof catalog.complete,'boolean');assert.ok(Array.isArray(catalog.phases)&&catalog.phases.length<=320);
  let previous=-1,partial=0;
  const directories=new Set();
  for(const phase of catalog.phases){
    assert.deepEqual(Object.keys(phase).sort(),['capture_sha256','captured','complete','directory','index','seconds']);
    assert.ok(Number.isInteger(phase.index)&&phase.index>previous&&phase.index<320);previous=phase.index;
    assert.equal(phase.seconds,phase.index/20);
    assert.match(phase.directory,/^joint-light-[A-Za-z0-9]+$/);
    assert.ok(!directories.has(phase.directory));directories.add(phase.directory);
    assert.match(phase.capture_sha256,/^[a-f0-9]{64}$/);
    assert.ok(Number.isInteger(phase.captured)&&phase.captured>=0&&phase.captured<=40);
    assert.equal(typeof phase.complete,'boolean');
    assert.ok(!phase.complete||phase.captured===40);
    partial+=!phase.complete;
  }
  assert.ok(partial<=1,'Only one partially captured phase may be in flight');
  assert.equal(catalog.complete,catalog.phases.length===320&&catalog.phases.every(row=>row.complete));
  return catalog;
}

export function validateCaptureAdvance(phase,payload){
  if(sha(payload)===phase.capture_sha256)return false;
  assert.equal(phase.complete,false,'Completed phase changed');
  const manifest=JSON.parse(payload.toString('utf8'));
  assert.equal(typeof manifest.complete,'boolean');
  assert.ok(Array.isArray(manifest.completed)&&manifest.completed.length>=phase.captured&&manifest.completed.length<=40);
  assert.ok(!manifest.complete||manifest.completed.length===40);
  manifest.completed.forEach((row,index)=>assert.equal(row.index,index,'Only sequential appended captures may advance'));
  // The old exact header and completed-prefix checksum must still match. The
  // capture owner then verifies every saved frame before publishing adoption.
  const prior={...manifest,complete:false,completed:manifest.completed.slice(0,phase.captured)};
  assert.equal(sha(JSON.stringify(prior)),phase.capture_sha256,'Old capture prefix/context changed');
  return true;
}
