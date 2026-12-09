// SPDX-License-Identifier: GPL-3.0-or-later
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { once } from 'node:events';
import { setTimeout as delay } from 'node:timers/promises';
import { request } from 'node:http';

test('real H.264 stream, controls and loopback request boundaries', { timeout: 20000 }, async () => {
  const child = spawn(process.execPath, ['server.mjs'], { env: { ...process.env, PORT: '18787', STREAM_AUDIO: '1', STOP_AT: new Date(Date.now() + 18000).toISOString() }, stdio: ['ignore', 'pipe', 'pipe'] });
  let output = '';
  child.stderr.on('data', chunk => { output = (output + chunk).slice(-2000); });
  try {
    await new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('exit', code => reject(new Error(`Server exited ${code}: ${output}`)));
      child.stdout.once('data', resolve);
    });
    // One finite startup allowance, then inspect the actual encoded output.
    await delay(4500);
    const base = 'http://127.0.0.1:18787';
    const getState = async () => (await fetch(base + '/api/state')).json();
    const state = await getState();
    assert.equal(state.error, ''); assert.equal(state.ready, true); assert.ok(state.frames >= 40);
    const playlist = await (await fetch(base + '/stream/live.m3u8')).text();
    const segment = playlist.split('\n').find(line => /^segment-\d+\.ts$/.test(line));
    assert.ok(segment, 'HLS contains a playable segment');
    const bytes = Buffer.from(await (await fetch(base + '/stream/' + segment)).arrayBuffer());
    const probe = JSON.parse(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'stream=codec_name,width,height', '-of', 'json', '-i', 'pipe:0'], { input: bytes, timeout: 5000 }).toString());
    assert.ok(probe.streams.some(s => s.codec_name === 'h264' && s.width === 1280 && s.height === 720));
    assert.ok(probe.streams.some(s => s.codec_name === 'aac'), 'soundtrack is muxed into the video segment');
    const pcm = execFileSync('ffmpeg', ['-v', 'error', '-i', 'pipe:0', '-map', '0:a:0', '-f', 's16le', '-'], { input: bytes, timeout: 5000, stdio: ['pipe', 'pipe', 'pipe'] });
    assert.ok(pcm.length > 1000);
    let peak = 0;
    for (let i = 0; i + 1 < pcm.length; i += 2) peak = Math.max(peak, Math.abs(pcm.readInt16LE(i)));
    assert.ok(peak > 100, 'AAC decodes to audible, non-silent samples');
    execFileSync('ffmpeg', ['-v', 'error', '-i', 'pipe:0', '-frames:v', '1', '-f', 'null', '-'], { input: bytes, timeout: 5000, stdio: ['pipe', 'pipe', 'pipe'] });
    const post = (body, extra = {}) => fetch(base + '/api/control', { method: 'POST', headers: { 'Content-Type': 'application/json', ...extra }, body });
    assert.equal((await post(JSON.stringify({color:'violet'}))).status, 200);
    assert.equal((await getState()).color, 'violet');
    assert.equal((await post('{')).status, 400);
    assert.equal((await post(JSON.stringify({color:'__proto__'}))).status, 400);
    assert.equal((await post('x'.repeat(513))).status, 413);
    assert.equal((await post('{}', {Origin:'https://example.com'})).status, 403);
    const wrongHostStatus = await new Promise((resolve, reject) => {
      const req = request(base, { headers: { Host: 'example.com' } }, res => { res.resume(); resolve(res.statusCode); });
      req.on('error', reject); req.end();
    });
    assert.equal(wrongHostStatus, 403);
    assert.equal((await fetch(base + '/stream/other-file')).status, 404);
    assert.equal((await fetch(base + '/snapshot.png')).headers.get('content-type'), 'image/png');
    const explore = await fetch(base + '/explore/');
    assert.equal(explore.status, 200);
    assert.match(await explore.text(), /h\/t[\s\S]*Hans Scharler/);
    assert.equal((await fetch(base + '/room3d.bundle.js')).status, 200);
    assert.equal((await fetch(base + '/THIRD_PARTY_NOTICES.txt')).status, 200);
  } finally {
    const exited = child.exitCode !== null ? Promise.resolve() : once(child, 'exit');
    child.kill('SIGTERM');
    await exited;
  }
});
