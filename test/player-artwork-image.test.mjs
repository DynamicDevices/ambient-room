// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {createCanvas,loadImage} from '@napi-rs/canvas';
import {neutralPlayerBase} from '../scripts/player-artwork-image.mjs';

test('preparation changes only the declared dynamic indicator slot',async()=>{
  const canvas=createCanvas(640,360),context=canvas.getContext('2d');
  context.fillStyle='#192837';context.fillRect(0,0,640,360);
  const before=context.getImageData(0,0,640,360).data;
  const png=await neutralPlayerBase(canvas.toBuffer('image/png'));
  context.drawImage(await loadImage(png),0,0);
  const after=context.getImageData(0,0,640,360).data;
  for(let y=0;y<360;y++)for(let x=0;x<640;x++){
    const offset=(y*640+x)*4;
    assert.deepEqual([...after.subarray(offset,offset+4)],x>=600&&x<610&&y>=22&&y<28?[90,98,107,255]:[...before.subarray(offset,offset+4)]);
  }
});

test('preparation refuses URLs, non-PNG and incorrect dimensions',async()=>{
  await assert.rejects(neutralPlayerBase('https://example.com/image.png'));
  await assert.rejects(neutralPlayerBase(Buffer.from('<svg/>')));
  await assert.rejects(neutralPlayerBase(createCanvas(10,10).toBuffer('image/png')));
});
