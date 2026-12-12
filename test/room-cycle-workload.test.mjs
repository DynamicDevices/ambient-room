// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {captureProgress} from '../scripts/complete-room-light-cycle.mjs';
import {newLightCycle} from '../scripts/room-light-cycle.mjs';
const scene='a'.repeat(64),graphics={renderer:'test-GPU'};
test('finite capture counts exact validated frames, not wrapper starts',()=>{
 const catalog=newLightCycle('pets',scene,graphics);
 assert.equal(captureProgress(catalog,'pets',scene),0);
 catalog.phases.push({index:0,seconds:0,directory:'joint-light-test',capture_sha256:'b'.repeat(64),captured:13,complete:false});
 assert.equal(captureProgress(catalog,'pets',scene),13);
 assert.throws(()=>captureProgress(catalog,'race',scene));
 assert.throws(()=>captureProgress(catalog,'pets','c'.repeat(64)));
 catalog.phases[0].complete=true;
 assert.throws(()=>captureProgress(catalog,'pets',scene));
});
