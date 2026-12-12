// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import { createPreviewState, setPreviewValue, ROOM_CHANNELS } from '../public/room-state.js';

test('Christmas is the preview default but an explicit off remains authoritative',()=>{
  const initial=createPreviewState();
  assert.equal(initial.christmas.mode,'on');
  assert.equal(setPreviewValue(initial,'christmas.mode','off').christmas.mode,'off');
  assert.equal(initial.christmas.mode,'on');
});

test('wardrobe doors are preview-only and independent of printer status',()=>{
  const initial=createPreviewState(),opened=setPreviewValue(initial,'wardrobe.door','open');
  assert.equal(initial.wardrobe.door,'closed');assert.equal(opened.wardrobe.door,'open');
  assert.deepEqual(opened.printers,initial.printers);assert.deepEqual(opened.lights,initial.lights);
  assert.throws(()=>setPreviewValue(initial,'wardrobe.door','unlocked'));
});

test('four lights are independent and updates do not mutate old state', () => {
  const initial = createPreviewState();
  for (const light of ['tall', 'small', 'soldering', 'ceiling']) {
    const updated = setPreviewValue(initial, `lights.${light}`, 'off');
    for (const other of Object.keys(initial.lights)) {
      assert.equal(updated.lights[other], other === light ? 'off' : 'on');
      assert.equal(initial.lights[other], 'on');
    }
  }
});
test('monitor content and printer states stay separate', () => {
  const initial = createPreviewState();
  const updated = setPreviewValue(setPreviewValue(initial, 'monitors.working', 'music'), 'printers.h2c', 'printing');
  assert.equal(updated.monitors.soldering, 'code');
  assert.equal(updated.printers.a1, 'unknown');
  assert.equal(updated.printers.h2c, 'printing');
});
test('unknown and unavailable are explicit, not off', () => {
  let state = createPreviewState();
  for (const value of ['unknown', 'unavailable']) {
    state = setPreviewValue(state, 'lights.tall', value);
    assert.equal(state.lights.tall, value);
  }
  assert.equal(state.panda.presence, 'unknown');
  assert.equal(state.heating.demand, 'unknown');
});
test('reject arbitrary paths, prototypes, scripts, URLs and malformed values', () => {
  const state = createPreviewState();
  for (const channel of ['__proto__', '__proto__.polluted', 'lights.constructor', 'lights.nope', null]) {
    assert.throws(() => setPreviewValue(state, channel, 'on'), TypeError);
  }
  for (const value of ['https://example.com', '<script>', true, {}, null, 1]) {
    assert.throws(() => setPreviewValue(state, 'monitors.working', value), TypeError);
  }
  assert.throws(() => setPreviewValue({ ...state, source: 'mqtt' }, 'lights.tall', 'on'), TypeError);
  assert.equal({}.polluted, undefined);
});
test('default instances and channel definitions cannot contaminate each other', () => {
  const first = createPreviewState();
  first.lights.tall = 'off';
  assert.equal(createPreviewState().lights.tall, 'on');
  assert.throws(() => ROOM_CHANNELS['lights.tall'].push('unsafe'), TypeError);
});
