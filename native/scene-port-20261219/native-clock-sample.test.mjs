// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import test from 'node:test';
import {sampleNativeClock} from './native-clock-sample.mjs';
import {remoteNowBounds} from '../../scripts/browser-room-transport.mjs';
test('reject a crossed wall tick, rather than mispairing its monotonic sample',()=>{
 const wall=[100,101,101,101],mono=[100.999,101.2];
 assert.deepEqual(sampleNativeClock({wallNow:()=>wall.shift(),monoNow:()=>mono.shift()}),{wallMs:101,monoMs:101.2});
});
test('bounded sampling refuses an unstable or backward clock',()=>{
 let wall=100;assert.throws(()=>sampleNativeClock({wallNow:()=>wall++,monoNow:()=>100}),/coherent/);
 const values=[100,99];assert.throws(()=>sampleNativeClock({wallNow:()=>values.shift(),monoNow:()=>100}),/Backward/);
});
test('original 1ms guard and immutable anchor still reject cumulative drift',()=>{
 const clock={lowerMs:-1,upperMs:1,anchorWallMs:100,anchorMonoMs:100.2};
 assert.deepEqual(remoteNowBounds(clock,{wallMs:200,monoMs:200.9}),{earliest:199,latest:201});
 assert.throws(()=>remoteNowBounds(clock,{wallMs:202,monoMs:200.9}),/Clock discontinuity/);
 assert.equal(clock.anchorMonoMs,100.2);assert.equal(clock.anchorWallMs,100);
});
