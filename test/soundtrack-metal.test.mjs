// SPDX-License-Identifier: GPL-3.0-or-later
import test from 'node:test';
import assert from 'node:assert/strict';
import { renderMetalWav } from '../soundtrack-metal.mjs';

test('original metal loop is deterministic, stereo, bounded and click-free at seam', () => {
  const wav = renderMetalWav();
  assert.deepEqual(wav, renderMetalWav());
  assert.equal(wav.readUInt16LE(22), 2);
  assert.equal(wav.readUInt32LE(24), 48000);
  assert.equal(wav.length, 44 + 12 * 48000 * 4);
  let peak = 0, square = 0;
  for (let i = 44; i < wav.length; i += 2) {
    const value = wav.readInt16LE(i);
    peak = Math.max(peak, Math.abs(value)); square += value ** 2;
  }
  assert.ok(peak > 10000 && peak < 30000);
  assert.ok(Math.sqrt(square / ((wav.length - 44) / 2)) > 1500);
  assert.equal(wav.readInt16LE(44), 0);
  assert.equal(wav.readInt16LE(wav.length - 2), 0);
});
