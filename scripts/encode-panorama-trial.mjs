// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { renderSoundtrackWav } from '../soundtrack.mjs';

const directory = resolve('artifacts');
await mkdir(directory, { recursive: true });
const output = join(directory, 'ambient-360-trial.mp4');
const temporary = await mkdtemp(join(tmpdir(), 'ambient-audio-trial-'));
try {
  const music = join(temporary, 'original-score.wav');
  await writeFile(music, renderSoundtrackWav(), { mode: 0o600 });
  // Finite offline trial. The picture is a static sphere, not animated live
  // state; live YouTube projection still requires its 360-degree setting.
  const encoder = spawn(process.env.FFMPEG || 'ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-n',
    '-loop', '1', '-framerate', '20', '-i', join(directory, 'panorama.png'),
    '-stream_loop', '-1', '-i', music, '-t', '12',
    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'libx264', '-preset', 'veryfast',
    '-threads', '2', '-pix_fmt', 'yuv420p', '-crf', '22', '-g', '40',
    '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart',
    '-metadata', 'title=Ambient Room — spherical trial with original music',
    '-metadata', 'comment=h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk; https://cheerlights.com/live/',
    output
  ], { stdio: ['ignore', 'ignore', 'pipe'] });
  let errors = '';
  encoder.stderr.on('data', data => { errors = (errors + data).slice(-1800); });
  const timer = setTimeout(() => encoder.kill('SIGTERM'), 60000);
  let code;
  try { [code] = await once(encoder, 'exit'); } finally { clearTimeout(timer); }
  if (code !== 0) throw new Error(`Trial encoding failed: ${errors}`);
  console.log(JSON.stringify({ output, seconds: 12, projection: 'equirectangular pixels; no MP4 spherical metadata injected', audio: 'original synthesis', broadcast: false }));
} finally {
  await rm(temporary, { recursive: true, force: true });
}
