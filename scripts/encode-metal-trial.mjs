// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import { writeFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { renderMetalWav } from '../soundtrack-metal.mjs';

await writeFile('artifacts/original-metal.wav', renderMetalWav(), { mode: 0o600, flag: 'wx' });
const result = spawnSync('ffmpeg', [
  '-hide_banner', '-loglevel', 'error', '-n',
  '-i', 'artifacts/ambient-360-trial.mp4', '-i', 'artifacts/original-metal.wav',
  '-map', '0:v:0', '-map', '1:a:0', '-t', '12', '-c:v', 'copy',
  '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
  '-metadata', 'title=Ambient Room — original instrumental synth-metal trial',
  '-metadata', 'comment=h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk; https://cheerlights.com/live/',
  'artifacts/ambient-360-metal-trial.mp4'
], { timeout: 60000, stdio: ['ignore', 'ignore', 'pipe'] });
if (result.status !== 0) throw new Error('Metal encoding failed: ' + result.stderr?.toString().slice(-1000));
console.log('Created original-metal.wav and ambient-360-metal-trial.mp4; video stream copied unchanged.');
