// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import { createCanvas, loadImage } from '@napi-rs/canvas';
import { holdingPanorama } from '../scripts/render-holding-panorama.mjs';

test('holding cards decode at broadcast size and differ by reason', async () => {
  const a = holdingPanorama('reconnecting'), b = holdingPanorama('unavailable');
  assert.notDeepEqual(a, b);
  const image = await loadImage(a);
  assert.equal(image.width, 1920); assert.equal(image.height, 1080);
  assert.deepEqual(a, holdingPanorama('reconnecting'));
});

test('invalid holding requests fail before producing an asset', () => {
  assert.throws(() => holdingPanorama('private-message'));
  assert.throws(() => holdingPanorama('reconnecting', 1, 1));
  assert.throws(() => holdingPanorama('reconnecting', Infinity, 1080));
});

test('eight complete cards include the forward view and wrap across the seam', async () => {
  for (const mode of ['reconnecting', 'unavailable']) {
    const image = await loadImage(holdingPanorama(mode));
    const canvas = createCanvas(image.width, image.height), ctx = canvas.getContext('2d');
    ctx.drawImage(image, 0, 0);
    const unit = image.width / 8;
    const pixel = (x, y) => [...ctx.getImageData(x, y, 1, 1).data];
    const y = Math.floor(image.height * .605);
    for (let i = 0; i < 8; i++) {
      assert.deepEqual(pixel(i * unit, y), [27, 48, 58, 255]);
      assert.deepEqual(pixel(i * unit + unit / 2, y), [16, 27, 38, 255]);
    }
    // Entire first sector, including the wrapped half-card, repeats at every
    // heading. This also covers text at the longitude seam, not just panels.
    const sector = ctx.getImageData(0, 0, unit, image.height).data;
    for (let i = 1; i < 8; i++) {
      assert.deepEqual(ctx.getImageData(i * unit, 0, unit, image.height).data, sector);
    }
  }
});
