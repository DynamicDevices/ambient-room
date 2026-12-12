// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import { createCanvas } from '@napi-rs/canvas';
import { writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

export function holdingPanorama(mode, width = 1920, height = 1080) {
  if (!['reconnecting', 'unavailable'].includes(mode)) throw new Error('Invalid holding mode');
  if (![width, height].every(Number.isInteger) || width < 320 || width > 2560
      || height < 180 || height > 1440) throw new Error('Invalid panorama size');
  const canvas = createCanvas(width, height), ctx = canvas.getContext('2d');
  ctx.fillStyle = '#101b26'; ctx.fillRect(0, 0, width, height);
  const unit = width / 8;
  // Eight centres, 45 degrees apart, including the longitude seam. A card
  // occupies only 26.1 degrees: at a 72-degree horizontal field of view,
  // at least one complete card fits even halfway between adjacent centres.
  // Draw both seam halves so wrapping viewers reconstruct the entire card.
  for (let i = 0; i <= 8; i++) {
    const x = unit * i, y = height / 2;
    ctx.fillStyle = '#1b303a';
    ctx.fillRect(x - unit * .29, y - height * .12, unit * .58, height * .24);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#d7e8d6'; ctx.font = `${Math.round(unit * .095)}px sans-serif`;
    ctx.fillText('Ambient Room', x, y - height * .07, unit * .52);
    ctx.fillStyle = '#e7c8a4'; ctx.font = `${Math.round(unit * .075)}px sans-serif`;
    if (mode === 'reconnecting') {
      ctx.fillText('Reconnecting', x, y, unit * .52);
    } else {
      ctx.fillText('Room status', x, y - height * .02, unit * .52);
      ctx.fillText('unavailable', x, y + height * .015, unit * .52);
    }
    ctx.fillStyle = '#afc1c4'; ctx.font = `${Math.round(unit * .05)}px sans-serif`;
    ctx.fillText('h/t Hans Scharler', x, y + height * .06, unit * .52);
    ctx.fillText('CheerLights Live', x, y + height * .087, unit * .52);
  }
  return canvas.toBuffer('image/png');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [mode, output, width = '1920', height = '1080', ...extra] = process.argv.slice(2);
  if (!output || extra.length) throw new Error('Usage: render-holding-panorama.mjs MODE OUTPUT [WIDTH HEIGHT]');
  await writeFile(output, holdingPanorama(mode, Number(width), Number(height)), { flag: 'wx' });
}
