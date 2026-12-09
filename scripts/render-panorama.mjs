// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// Offline encoder preparation, not automation of the user's browser/session.
import { mkdtemp, mkdir, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createCanvas, loadImage } from '@napi-rs/canvas';

const source = process.env.ROOM_URL || 'http://127.0.0.1:8787/explore/';
const url = new URL(source);
if (url.origin !== 'http://127.0.0.1:8787' || url.pathname !== '/explore/') throw new Error('Only the local room capture is allowed');
url.searchParams.set('capture', 'panorama');
const preview = process.env.ROOM_CAPTURE_QUALITY === 'preview';
if (preview) url.searchParams.set('quality', 'preview');
const width=preview?1280:2560, height=preview?720:1440;
const output = resolve(process.argv[2] || 'artifacts/panorama.png');
await mkdir(resolve(output, '..'), { recursive: true });
const profile = await mkdtemp(join(tmpdir(), 'ambient-render-'));
let stderr = '';
try {
  const chrome = spawn(process.env.CHROME || '/usr/bin/google-chrome', [
    '--headless=new', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-sync', '--disable-extensions',
    '--disable-dev-shm-usage', '--hide-scrollbars', '--force-device-scale-factor=1',
    '--use-gl=angle', '--use-angle=swiftshader-webgl',
    '--run-all-compositor-stages-before-draw', '--virtual-time-budget=5000',
    `--window-size=${width},${height}`, `--user-data-dir=${profile}`, `--screenshot=${output}`, url.href
  ], { stdio: ['ignore', 'ignore', 'pipe'] });
  chrome.stderr.on('data', chunk => { stderr = (stderr + chunk).slice(-2000); });
  const deadline = setTimeout(() => chrome.kill('SIGTERM'), 45000);
  let code;
  try { [code] = await once(chrome, 'exit'); } finally { clearTimeout(deadline); }
  if (code !== 0) throw new Error(`Renderer exited ${code}: ${stderr}`);
  const bytes = await readFile(output);
  const image = await loadImage(bytes);
  if (image.width !== width || image.height !== height) throw new Error('Wrong panorama dimensions');
  const canvas = createCanvas(64, 36), context = canvas.getContext('2d');
  context.drawImage(image, 0, 0, 64, 36);
  const pixels = context.getImageData(0, 0, 64, 36).data;
  const colours = new Set();
  for (let i = 0; i < pixels.length; i += 4) colours.add(`${pixels[i]>>4},${pixels[i+1]>>4},${pixels[i+2]>>4}`);
  if (colours.size < 12) throw new Error(`Panorama appears blank (${colours.size} colours)`);
  console.log(JSON.stringify({ output, quality:preview?'preview-no-shadows':'full', width: image.width, height: image.height, bytes: bytes.length, sandbox: 'Browser default retained', inspectVisuallyBeforeBroadcast: true }));
} finally {
  // Only this fresh, credential-free renderer profile; never a user profile.
  await rm(profile, { recursive: true, force: true });
}
