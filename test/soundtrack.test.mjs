// SPDX-License-Identifier: GPL-3.0-or-later
import test from 'node:test';
import assert from 'node:assert/strict';
import { renderSoundtrackWav } from '../soundtrack.mjs';
import { loopSeconds, stepNotes } from '../public/room-score.js';

test('original score renders a deterministic, bounded, seamless PCM loop', () => {
  const wav = renderSoundtrackWav();
  assert.deepEqual(wav, renderSoundtrackWav());
  assert.equal(wav.toString('ascii', 0, 4), 'RIFF');
  assert.equal(wav.readUInt32LE(24), 48000);
  assert.equal(wav.length, 44 + Math.round(loopSeconds * 48000) * 2);
  let square = 0, peak = 0;
  for (let i = 44; i < wav.length; i += 2) {
    const value = wav.readInt16LE(i);
    square += value ** 2; peak = Math.max(peak, Math.abs(value));
  }
  assert.ok(Math.sqrt(square / ((wav.length - 44) / 2)) > 100);
  assert.ok(peak < 32767, 'no clipping');
  assert.ok(Math.abs(wav.readInt16LE(44) - wav.readInt16LE(wav.length - 2)) < 100, 'no large loop-boundary click');
  assert.deepEqual(stepNotes(0), stepNotes(64));
});
