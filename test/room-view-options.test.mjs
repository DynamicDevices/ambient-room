// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import { bindChairVisibility } from '../public/room-view-options.js';

test('chair starts hidden even when a restored control says on', () => {
  const chair = { visible: true };
  const control = { value: 'on' };
  bindChairVisibility(chair, control, () => {});
  assert.equal(chair.visible, false);
  assert.equal(control.value, 'off');
});

test('chair can be shown and hidden, refreshing cached shadows', () => {
  const chair = { visible: true };
  const control = {};
  let invalidations = 0;
  bindChairVisibility(chair, control, () => { invalidations++; });
  for (const [value, visible] of [['on', true], ['off', false], ['invalid', false]]) {
    control.value = value;
    control.onchange();
    assert.equal(chair.visible, visible);
  }
  assert.equal(invalidations, 3);
});
