// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {withRenderBenchmark,benchmarkValues,validateDrawCounters} from '../scripts/room-render-benchmark.mjs';
test('full-room draws need positive integer calls/triangles and nonnegative integer points',()=>{
  validateDrawCounters({calls:1,triangles:8,points:0});
  for(const name of ['calls','triangles','points'])for(const value of [undefined,null,'1',NaN,Infinity,-Infinity,-1,.5]){
    assert.throws(()=>validateDrawCounters({calls:1,triangles:2,points:3,[name]:value}),new RegExp(name));
  }
  for(const name of ['calls','triangles'])assert.throws(()=>validateDrawCounters({calls:1,triangles:2,points:0,[name]:0}),new RegExp(name));
});
test('timing instrumentation is reversible and refuses unknown/duplicate hooks',async()=>{
  const source=await readFile(new URL('../public/room3d.js',import.meta.url),'utf8');
  assert.equal(withRenderBenchmark(source),source);
  assert.equal(withRenderBenchmark(source,512).replace('faceSize:capturePreview?128:512','faceSize:capturePreview?128:1024'),source);
  assert.equal((withRenderBenchmark(source).match(/\bbenchmarkFrame\(/g)??[]).length,1);
  assert.throws(()=>withRenderBenchmark(source.replace('},benchmarkFrame(', '},missingBenchmark(')));
  assert.throws(()=>withRenderBenchmark(source,256));
  assert.throws(()=>withRenderBenchmark('unrelated'));
  assert.throws(()=>withRenderBenchmark(source+source));
});
test('the actual sole benchmark waits for GPU completion and restores counters on failure',async()=>{
 const source=await readFile(new URL('../public/room3d.js',import.meta.url),'utf8');
 const method=source.slice(source.indexOf('benchmarkFrame(snapshot,'),source.indexOf('},render(snapshot,seconds,layer='));
 const calls=[],renderer={info:{autoReset:true,reset(){calls.push('reset');},render:{calls:7,triangles:8,points:9}},
   getContext:()=>({finish(){calls.push('finish');}})};
 const hook=vm.runInNewContext('({'+method+'}})',{renderer,performance:{now(){calls.push('clock');return calls.length;}}});
 hook.render=(...args)=>{calls.push('render');assert.equal(args[5],false);return {width:1920,height:1080};};
 const result=hook.benchmarkFrame({},0);
 assert.deepEqual(calls,['reset','clock','render','finish','clock']);
 assert.equal(result.points,9);assert.equal(result.gpu_completion_barrier,true);assert.equal(renderer.info.autoReset,true);
 hook.render=()=>{throw Error('draw failed');};assert.throws(()=>hook.benchmarkFrame({},0),/draw failed/);
 assert.equal(renderer.info.autoReset,true);
 renderer.getContext=()=>({finish(){throw Error('GPU failed');}});hook.render=()=>({});
 assert.throws(()=>hook.benchmarkFrame({},0),/GPU failed/);assert.equal(renderer.info.autoReset,true);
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
