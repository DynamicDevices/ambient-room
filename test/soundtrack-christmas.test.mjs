// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {renderChristmasSoundtrackWav} from '../soundtrack-christmas.mjs';
import {stepNotes,steps,loopSeconds} from '../public/room-christmas-score.js';

test('Christmas score is original deterministic gentle PCM with a bounded loop seam',()=>{
  const wav=renderChristmasSoundtrackWav();
  assert.equal(createHash('sha256').update(wav).digest('hex'),'0b2a37b56b51fbc8fe0975c114c9e21476a195d811d1bbb9275d2d405ab035d3','shared browser PCM preserves the existing preview exactly');
  assert.deepEqual(wav,renderChristmasSoundtrackWav());
  assert.equal(wav.toString('ascii',0,4),'RIFF');
  assert.equal(wav.readUInt32LE(24),48000);
  assert.equal(wav.readUInt16LE(22),1);
  assert.equal(wav.readUInt16LE(34),16);
  assert.equal(wav.length,44+Math.round(loopSeconds*48000)*2);
  let peak=0,square=0;
  for(let i=44;i<wav.length;i+=2){const value=wav.readInt16LE(i);peak=Math.max(peak,Math.abs(value));square+=value*value;}
  const rms=Math.sqrt(square/((wav.length-44)/2));
  assert.ok(rms>100,'audible, not silence');
  assert.ok(peak<32767*.25,'gentle sample-peak headroom, not a loudness/listener verdict');
  assert.ok(Math.abs(wav.readInt16LE(44)-wav.readInt16LE(wav.length-2))<100,'no large sample discontinuity');
  assert.deepEqual(stepNotes(0),stepNotes(steps));
  for(let i=0;i<steps;i++)for(const event of stepNotes(i))assert.ok(['felt','bell','bass'].includes(event.type));
  assert.throws(()=>stepNotes(-1));assert.throws(()=>stepNotes(.5));
});
