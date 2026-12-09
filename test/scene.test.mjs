// SPDX-License-Identifier: GPL-3.0-or-later
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeScene, initialState, updateState } from '../scene.mjs';
test('only explicit scene commands are accepted', () => {
  const state = initialState();
  assert.equal(updateState(state, { color: 'violet' }, 10), true);
  assert.equal(state.color, 'violet');
  for (const value of [null, [], {}, {color:'__proto__'}, {color:'constructor'}, {weather:'storm'}, {wave:false}, {color:'blue',weather:'rain'}]) assert.equal(updateState(state, value, 20), false);
  assert.equal(updateState(state, {weather:'clear'}, 21), true);
  assert.equal(updateState(state, {wave:true}, 22), true);
  assert.equal(state.waveAt, 22);
});
test('frames are RGBA, deterministic and actually change with time and controls', () => {
  const scene = makeScene(), state = initialState();
  const first = Buffer.from(scene.draw(1, state).data());
  assert.equal(first.length, 640 * 360 * 4);
  assert.deepEqual(Buffer.from(scene.draw(1, state).data()), first);
  assert.notDeepEqual(Buffer.from(scene.draw(2, state).data()), first);
  updateState(state, {color:'mint'}, 0);
  assert.notDeepEqual(Buffer.from(scene.draw(1, state).data()), first);
});
