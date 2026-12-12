// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {withLampStatusLayer} from '../scripts/lamp-status-layer.mjs';
import {withOfflineRoomCapture} from '../scripts/offline-room-capture.mjs';
import {exportStatusCoverage,STATUS_COVERAGE_CONTEXTS} from '../scripts/export-lamp-status-coverage.mjs';
import {exportStatusFloatRegion} from '../scripts/export-lamp-status-float-region.mjs';
import {exportStatusSamplingMap} from '../scripts/export-lamp-status-sampling-map.mjs';

const source=Buffer.from('const lampStatus = new Sprite(m); const layers = {panda: []};');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');

test('diagnostic adds only the status layer without modifying source bytes',()=>{
  const before=Buffer.from(source);
  const result=withLampStatusLayer(source,sha(source));
  assert.deepEqual(source,before);
  assert.equal(result.toString(),source.toString().replace('const layers = {','const layers = { lampStatus: [lampStatus],'));
  assert.notEqual(sha(result),sha(source));
});

test('changed or ambiguous source cannot be instrumented',()=>{
  for(const candidate of [Buffer.concat([source,source]),Buffer.from('const layers = {};'),Buffer.from('invalid')]){
    assert.throws(()=>withLampStatusLayer(candidate,sha(candidate)));
  }
  assert.throws(()=>withLampStatusLayer(source,'a'.repeat(64)));
  assert.throws(()=>withLampStatusLayer(source,'not-a-hash'));
});

test('float32 diagnostic is a bounded region, and requires exact export marker',()=>{
  assert.throws(()=>withLampStatusLayer(source,sha(source),{floatRegion:true}));
  const original=Buffer.concat([source,Buffer.from(' const linearResult = (pixels) => {return pixels;};')]);
  const result=withLampStatusLayer(original,sha(original),{floatRegion:true});
  const text=result.toString();
  assert.ok(text.includes('x:970,y:488,width:106,height:33'));
  assert.ok(text.includes("format:'linear-premultiplied-rgba32le'"));
  assert.doesNotThrow(()=>new Function(text));
  assert.throws(()=>withLampStatusLayer(original,sha(original),{floatRegion:1}));
});

test('capture diagnostics refuse missing bindings before a browser starts',async()=>{
  await assert.rejects(withOfflineRoomCapture(()=>{}, {lampStatusFloatRegion:true}));
  await assert.rejects(withOfflineRoomCapture(()=>{}, {lampStatusCubeRegion:true}));
  await assert.rejects(withOfflineRoomCapture(()=>{}, {lampStatusSampleMap:true}));
  await assert.rejects(exportStatusCoverage('invalid','a'.repeat(64)));
  await assert.rejects(exportStatusCoverage('a'.repeat(64),'invalid'));
  await assert.rejects(exportStatusFloatRegion('invalid'));
  await assert.rejects(exportStatusSamplingMap('invalid'));
  assert.ok(Object.isFrozen(STATUS_COVERAGE_CONTEXTS));
  assert.ok(STATUS_COVERAGE_CONTEXTS.every(Object.isFrozen));
});

test('cube diagnostic reads only a fixed face region without modifying rendering',()=>{
  const original=Buffer.concat([source,Buffer.from(' const linearResult = (pixels) => {return pixels;}; const p={render({ readPixels = false, readLinearPixels = false } = {}) {}};')]);
  const result=withLampStatusLayer(original,sha(original),{cubeRegion:true});
  assert.ok(result.toString().includes('readRenderTargetPixels(cube,300,420,210,90,pixels,5)'));
  assert.doesNotThrow(()=>new Function(result.toString()));
  assert.throws(()=>withLampStatusLayer(original,sha(original),{cubeRegion:true,floatRegion:true}));
});

test('projection weights come from synthetic one-hot texels, not room values',()=>{
  const original=Buffer.concat([source,Buffer.from(' const linearResult = (pixels) => {return pixels;}; const p={render({ readPixels = false, readLinearPixels = false } = {}) {}};')]);
  const result=withLampStatusLayer(original,sha(original),{floatRegion:true,sampleMap:true});
  assert.ok(result.toString().includes('gl_FragCoord.x'));
  assert.ok(result.toString().includes('pixels=panorama.readStatusWeights()'));
  assert.doesNotThrow(()=>new Function(result.toString()));
  assert.throws(()=>withLampStatusLayer(original,sha(original),{sampleMap:true}));
});
