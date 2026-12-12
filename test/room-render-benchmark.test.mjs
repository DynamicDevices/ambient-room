// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {withRenderBenchmark,benchmarkHook,benchmarkValues} from '../scripts/room-render-benchmark.mjs';
test('timing instrumentation is reversible and refuses unknown/duplicate hooks',async()=>{
  const source=await readFile(new URL('../public/room3d.js',import.meta.url),'utf8');
  assert.equal(withRenderBenchmark(source).replace(benchmarkHook,''),source);
  assert.equal(withRenderBenchmark(source,512).replace(benchmarkHook,'').replace('faceSize:capturePreview?128:512','faceSize:capturePreview?128:1024'),source);
  assert.throws(()=>withRenderBenchmark(source,256));
  assert.throws(()=>withRenderBenchmark('unrelated'));
  assert.throws(()=>withRenderBenchmark(source+source));
});
test('entire finite cycle has valid diverse synthetic state, not just lamp variations',()=>{
  const seen=new Map();
  for(let index=0;index<320;index++)for(const row of benchmarkValues(index)){
    if(!seen.has(row.channel))seen.set(row.channel,new Set());seen.get(row.channel).add(JSON.stringify([row.value,row.progress]));
  }
  assert.equal(seen.size,18);
  for(const channel of ['lights.tall','monitors.soldering','outside.time','outside.weather','printers.a1',
    'heating.temperature','wardrobe.door','panda.presence','christmas.mode','scalextric.mode'])assert.ok(seen.get(channel).size>1,channel);
});
