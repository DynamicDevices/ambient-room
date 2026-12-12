// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
import http from 'node:http';
import { readFile, writeFile, readdir, stat, mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { performance } from 'node:perf_hooks';
import { makeScene, initialState, updateState } from './scene.mjs';
import { renderSoundtrackWav } from './soundtrack.mjs';
import { makeCheerLightsFeed } from './cheerlights.mjs';

const root = dirname(fileURLToPath(import.meta.url));
const port = Number(process.env.PORT || 8787);
if (!Number.isInteger(port) || port < 1024 || port > 65535) throw new Error('PORT must be 1024–65535');
const work = await mkdtemp(join(tmpdir(), 'ambient-room-'));
const streamAudio = process.env.STREAM_AUDIO === '1';
const soundtrack = join(work, 'soundtrack.wav');
if (streamAudio) await writeFile(soundtrack, renderSoundtrackWav(), { mode: 0o600 });
const fps = 20;
const started = performance.now();
const elapsed = () => (performance.now() - started) / 1000;
const state = initialState();
const cheerlights = makeCheerLightsFeed();
const scene = makeScene();
let frames = 0, skipped = 0, encodeReady = false, encoderFailure = '', stderr = '', stopping = false;
const ffmpeg = spawn(process.env.FFMPEG || 'ffmpeg', [
  '-hide_banner', '-loglevel', 'warning', '-f', 'rawvideo', '-pixel_format', 'rgba',
  '-video_size', '640x360', '-framerate', String(fps), '-i', 'pipe:0',
  ...(streamAudio ? ['-stream_loop', '-1', '-i', soundtrack, '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'aac', '-b:a', '128k'] : ['-an']),
  '-vf', 'scale=1280:720:flags=neighbor', '-c:v', 'libx264', '-preset', 'veryfast',
  '-tune', 'zerolatency', '-threads', '2', '-pix_fmt', 'yuv420p',
  '-b:v', '1000k', '-maxrate', '1200k', '-bufsize', '2000k',
  '-g', String(fps), '-keyint_min', String(fps), '-sc_threshold', '0',
  '-f', 'hls', '-hls_time', '1', '-hls_list_size', '6',
  '-hls_flags', 'delete_segments+independent_segments+temp_file',
  '-hls_segment_filename', join(work, 'segment-%06d.ts'), join(work, 'live.m3u8')
], { stdio: ['pipe', 'ignore', 'pipe'] });
ffmpeg.stderr.on('data', data => { stderr = (stderr + data.toString()).slice(-1800); });
ffmpeg.on('error', error => { encoderFailure = error.message; console.error('Encoder failed:', error.message); });
ffmpeg.on('exit', code => {
  if (!stopping) { encoderFailure = `Encoder exited (${code}): ${stderr}`; console.error(encoderFailure); }
});
ffmpeg.stdin.on('error', error => { if (!stopping) encoderFailure = error.message; });
let writable = true;
ffmpeg.stdin.on('drain', () => { writable = true; });
const ticker = setInterval(() => {
  if (encoderFailure || stopping) return;
  if (!writable) { skipped++; return; }
  const canvas = scene.draw(elapsed(), state);
  writable = ffmpeg.stdin.write(canvas.data());
  frames++;
}, 1000 / fps);

const staticFiles = new Map([
  ['/', ['public/index.html', 'text/html; charset=utf-8']],
  ['/explore', ['public/room3d.html', 'text/html; charset=utf-8']],
  ['/explore/', ['public/room3d.html', 'text/html; charset=utf-8']],
  ['/room3d.css', ['public/room3d.css', 'text/css; charset=utf-8']],
  ['/room3d.bundle.js', ['public/room3d.bundle.js', 'text/javascript; charset=utf-8']],
  ['/room-christmas-pcm-worker.js', ['public/room-christmas-pcm-worker.js', 'text/javascript; charset=utf-8']],
  ['/room-christmas-pcm.js', ['public/room-christmas-pcm.js', 'text/javascript; charset=utf-8']],
  ['/room-christmas-score.js', ['public/room-christmas-score.js', 'text/javascript; charset=utf-8']],
  ['/room-score.js', ['public/room-score.js', 'text/javascript; charset=utf-8']],
  ['/room-everyday-pcm-worker.js', ['public/room-everyday-pcm-worker.js', 'text/javascript; charset=utf-8']],
  ['/room-everyday-pcm.js', ['public/room-everyday-pcm.js', 'text/javascript; charset=utf-8']],
  ['/after-the-workbench.wav', ['public/after-the-workbench.wav', 'audio/wav']],
  ['/room3d.bundle.js.LEGAL.txt', ['public/room3d.bundle.js.LEGAL.txt', 'text/plain; charset=utf-8']],
  ['/THIRD_PARTY_NOTICES.txt', ['public/THIRD_PARTY_NOTICES.txt', 'text/plain; charset=utf-8']],
  ['/app.js', ['public/app.js', 'text/javascript; charset=utf-8']],
  ['/style.css', ['public/style.css', 'text/css; charset=utf-8']],
  ['/hls.js', ['node_modules/hls.js/dist/hls.min.js', 'text/javascript; charset=utf-8']]
]);
function send(res, status, body, type = 'application/json') {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
    'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; worker-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'" });
  res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}
const server = http.createServer(async (req, res) => {
  try {
    const host = req.headers.host;
    if (![ `127.0.0.1:${port}`, `localhost:${port}` ].includes(host)) return send(res, 403, { error: 'Local host only' });
    if (req.headers.origin && req.headers.origin !== `http://${host}`) return send(res, 403, { error: 'Same-origin only' });
    if (req.headers['sec-fetch-site'] === 'cross-site') return send(res, 403, { error: 'Cross-site request rejected' });
    const path = new URL(req.url, `http://${host}`).pathname;
    if(path==='/api/cheerlights' && req.method==='GET')return send(res,200,await cheerlights());
    if (path === '/api/state' && req.method === 'GET') {
      let bytes = 0, duration = 0;
      try {
        const playlist = await readFile(join(work, 'live.m3u8'), 'utf8');
        encodeReady = true;
        duration = [...playlist.matchAll(/#EXTINF:([\d.]+)/g)].reduce((sum, m) => sum + Number(m[1]), 0);
        for (const name of playlist.split('\n').filter(line => /^segment-\d+\.ts$/.test(line))) {
          try { bytes += (await stat(join(work, name))).size; } catch {}
        }
      } catch { encodeReady = false; }
      return send(res, 200, { ...state, seconds: elapsed(), frames, skipped,
        fps: frames / Math.max(elapsed(), 1), ready: encodeReady && !encoderFailure,
        error: encoderFailure, encoderPid: ffmpeg.pid,
        kbps: duration ? Math.round(bytes * 8 / duration / 1000) : 0,
        format: 'H.264 · 1280×720 · 20 fps · silent' });
    }
    if (path === '/api/control' && req.method === 'POST') {
      if (!req.headers['content-type']?.startsWith('application/json')) return send(res, 415, { error: 'Use JSON' });
      let body = '', size = 0;
      for await (const chunk of req) {
        size += chunk.length;
        if (size > 512) return send(res, 413, { error: 'Command too large' });
        body += chunk;
      }
      let command;
      try { command = JSON.parse(body); } catch { return send(res, 400, { error: 'Invalid JSON' }); }
      if (!updateState(state, command, elapsed())) return send(res, 400, { error: 'Unknown command' });
      return send(res, 200, { ok: true, state });
    }
    if (req.method !== 'GET') return send(res, 405, { error: 'Method not allowed' });
    if (path === '/snapshot.png') return send(res, 200, await scene.canvas.encode('png'), 'image/png');
    if (staticFiles.has(path)) {
      const [file, type] = staticFiles.get(path);
      return send(res, 200, await readFile(join(root, file)), type);
    }
    if (/^\/stream\/(live\.m3u8|segment-\d+\.ts)$/.test(path)) {
      const file = path.slice('/stream/'.length);
      try { return send(res, 200, await readFile(join(work, file)), file.endsWith('.m3u8') ? 'application/vnd.apple.mpegurl' : 'video/mp2t'); }
      catch { return send(res, 404, { error: 'Segment not ready; reload the feed' }); }
    }
    return send(res, 404, { error: 'Not found' });
  } catch (error) { console.error(error.message); if (!res.headersSent) send(res, 500, { error: 'Request failed' }); else res.end(); }
});
server.listen(port, '127.0.0.1', () => console.log(`After Hours: http://127.0.0.1:${port} (encoder ${ffmpeg.pid})`));
server.on('error', error => { console.error(error.message); shutdown(); process.exitCode = 1; });
async function shutdown() {
  if (stopping) return;
  stopping = true; clearInterval(ticker); server.close(); server.closeAllConnections();
  ffmpeg.stdin.destroy(); ffmpeg.kill('SIGTERM');
  const killTimer = setTimeout(() => ffmpeg.kill('SIGKILL'), 2000);
  killTimer.unref();
  if (ffmpeg.exitCode === null && ffmpeg.pid) await new Promise(resolve => ffmpeg.once('exit', resolve));
  clearTimeout(killTimer);
  await rm(work, { recursive: true, force: true });
}
process.on('SIGINT', shutdown); process.on('SIGTERM', shutdown);
// Bound unattended local execution; an approval expiry may shorten this further.
const until = process.env.STOP_AT ? Date.parse(process.env.STOP_AT) - Date.now() : 24 * 3600 * 1000;
if (!Number.isFinite(until) || until <= 0) { await shutdown(); throw new Error('STOP_AT must be a future ISO timestamp'); }
setTimeout(shutdown, Math.min(until, 24 * 3600 * 1000)).unref();
