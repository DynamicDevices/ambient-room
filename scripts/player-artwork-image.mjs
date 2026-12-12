// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import {createCanvas,loadImage} from '@napi-rs/canvas';

// This slot is a separate live-colour field. Define its prepared neutral base
// explicitly; do not relax asset hashes or clip room-reconstruction residuals.
export async function neutralPlayerBase(png){
  assert.ok(Buffer.isBuffer(png)&&png.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex')),'Actual PNG bytes required, never a URL');
  const image=await loadImage(png);assert.equal(image.width,640);assert.equal(image.height,360);
  const canvas=createCanvas(640,360),context=canvas.getContext('2d');
  context.drawImage(image,0,0);context.fillStyle='#5a626b';context.fillRect(600,22,10,6);
  return canvas.toBuffer('image/png');
}
