// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// Offline encoder preparation, not automation of the user's browser/session.
import { mkdtemp, mkdir, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createCanvas, loadImage } from '@napi-rs/canvas';
import { connectCapturePipe } from './capture-cdp.mjs';

const source = process.env.ROOM_URL || 'http://127.0.0.1:8787/explore/';
const url = new URL(source);
if (url.origin !== 'http://127.0.0.1:8787' || url.pathname !== '/explore/') throw new Error('Only the local room capture is allowed');
url.searchParams.set('capture', 'panorama');
const lamp = process.env.ROOM_CAPTURE_LAMP;
const panda = process.env.ROOM_CAPTURE_PANDA;
if(panda!==undefined){
  if(!['present','absent','unknown'].includes(panda))throw new Error('Invalid Panda capture presence');
  url.searchParams.set('panda',panda);
}
if (lamp !== undefined) {
  if (!['on', 'off', 'unknown', 'unavailable'].includes(lamp)) throw new Error('Invalid capture lamp state');
  url.searchParams.set('lamp', lamp);
}
const preview = process.env.ROOM_CAPTURE_QUALITY === 'preview';
if (preview) url.searchParams.set('quality', 'preview');
const width=preview?1280:2560, height=preview?720:1440;
const output = resolve(process.argv[2] || 'artifacts/panorama.png');
await mkdir(resolve(output, '..'), { recursive: true });
const profile = await mkdtemp(join(tmpdir(), 'ambient-render-'));
let stderr = '';
let chrome, cdp, deadline;
function stopCaptureBrowser(signal = 'SIGTERM') {
  if (!chrome?.pid) return;
  // Brave's launcher can exit while its descendants still own the CDP pipe.
  // This fresh child has its own process group; never target a user's browser.
  try { process.kill(-chrome.pid, signal); }
  catch (error) { if (error.code !== 'ESRCH') throw error; }
}
try {
  chrome = spawn(process.env.CHROME || '/usr/bin/brave-browser', [
    '--headless=new', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-sync', '--disable-extensions',
    '--disable-dev-shm-usage', '--hide-scrollbars', '--force-device-scale-factor=1',
    '--use-gl=angle', '--use-angle=swiftshader-webgl',
    '--remote-debugging-pipe',
    `--window-size=${width},${height}`, `--user-data-dir=${profile}`, 'about:blank'
  ], { detached: true, stdio: ['ignore', 'ignore', 'pipe', 'pipe', 'pipe'] });
  chrome.stderr.on('data', chunk => { stderr = (stderr + chunk).slice(-2000); });
  cdp = connectCapturePipe(chrome);
  // Wait for the real render acknowledgement, not a virtual clock budget.
  deadline = setTimeout(() => stopCaptureBrowser(), 45000);
  const { targetId } = await cdp('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp('Target.attachToTarget', { targetId, flatten: true });
  await cdp('Page.enable', {}, sessionId);
  await cdp('Runtime.enable', {}, sessionId);
  await cdp('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: false
  }, sessionId);
  await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `
    window.__captureReady = new Promise((resolve, reject) => {
      window.addEventListener('error', e => reject(new Error(e.message)), {once:true});
      window.addEventListener('unhandledrejection', e => reject(new Error(String(e.reason))), {once:true});
      const observer = new MutationObserver(() => {
        if (document.documentElement?.dataset.panorama === 'ready') { observer.disconnect(); resolve(true); }
        const failure = document.querySelector('#failure');
        if (failure && !failure.hidden) { observer.disconnect(); reject(new Error(failure.textContent)); }
      });
      observer.observe(document, {subtree:true, attributes:true, childList:true});
    });
    window.__captureReady.catch(() => {});
  ` }, sessionId);
  const navigation = await cdp('Page.navigate', { url: url.href }, sessionId);
  if (navigation.errorText) throw new Error(`Navigation failed: ${navigation.errorText}`);
  const ready = await cdp('Runtime.evaluate', {
    expression: 'window.__captureReady', awaitPromise: true, returnByValue: true
  }, sessionId);
  if (ready.exceptionDetails || ready.result?.value !== true) {
    throw new Error(`Scene capture failed: ${ready.exceptionDetails?.exception?.description || 'no render acknowledgement'}`);
  }
  const chromeHidden=await cdp('Runtime.evaluate',{
    expression:`document.body.classList.contains('panorama-capture') &&
      [...document.querySelectorAll('header,.heading,.workspace>aside,.view-toolbar,.view-bottom,.scene-caption,.notes,footer')]
      .every(node=>getComputedStyle(node).visibility==='hidden')`,returnByValue:true
  },sessionId);
  if(chromeHidden.exceptionDetails || chromeHidden.result?.value!==true)throw new Error('Page controls would leak into the broadcast capture');
  const { data } = await cdp('Page.captureScreenshot', {
    format: 'png', clip: { x: 0, y: 0, width, height, scale: 1 }, captureBeyondViewport: true
  }, sessionId);
  await writeFile(output, Buffer.from(data, 'base64'));
  const bytes = await readFile(output);
  const image = await loadImage(bytes);
  if (image.width !== width || image.height !== height) throw new Error('Wrong panorama dimensions');
  const canvas = createCanvas(64, 36), context = canvas.getContext('2d');
  context.drawImage(image, 0, 0, 64, 36);
  const pixels = context.getImageData(0, 0, 64, 36).data;
  const colours = new Set();
  for (let i = 0; i < pixels.length; i += 4) colours.add(`${pixels[i]>>4},${pixels[i+1]>>4},${pixels[i+2]>>4}`);
  if (colours.size < 12) throw new Error(`Panorama appears blank (${colours.size} colours)`);
  console.log(JSON.stringify({ output, lamp:lamp || 'preview-default', quality:preview?'preview-no-shadows':'full', width: image.width, height: image.height, bytes: bytes.length, sandbox: 'Browser default retained', inspectVisuallyBeforeBroadcast: true }));
} catch (error) {
  throw new Error(`${error.message}\n${stderr}`);
} finally {
  clearTimeout(deadline);
  if (chrome) {
    let closeDeadline;
    try {
      await Promise.race([
        cdp?.('Browser.close').catch(() => {}),
        new Promise(resolve => { closeDeadline = setTimeout(resolve, 2000); })
      ]);
    } finally { clearTimeout(closeDeadline); }
    const exited = chrome.exitCode === null && chrome.signalCode === null ? once(chrome, 'exit') : Promise.resolve();
    stopCaptureBrowser();
    const killDeadline = setTimeout(() => stopCaptureBrowser('SIGKILL'), 3000);
    try { await exited; } finally { clearTimeout(killDeadline); }
    for (const pipe of chrome.stdio) pipe?.destroy();
  }
  // Only this fresh, credential-free renderer profile; never a user profile.
  await rm(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
}
