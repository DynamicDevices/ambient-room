// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite offline actual scene timing, not a sender/capture/encoder acceptance.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {withRenderBenchmark,benchmarkValues} from './room-render-benchmark.mjs';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {originalRoomFixture} from './room-export-fixtures.mjs';
assert.ok(process.argv.length>=3&&process.argv.length<=5,'Usage: benchmark-room-gpu.mjs PRIVATE_OUTPUT_PARENT [512|1024 [profile]]');
const faceSize=Number(process.argv[3]??1024);assert.ok([512,1024].includes(faceSize));
const profileOnly=process.argv[4]==='profile';assert.ok(process.argv[4]===undefined||profileOnly);
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const entry=new URL('../public/room3d.js',import.meta.url).pathname;
const options={entryPoints:[entry],bundle:true,format:'esm',write:false,logLevel:'silent'};
const frozenUrl=new URL('../public/room3d.bundle.js',import.meta.url),frozen=sha(await readFile(frozenUrl));
const ordinary=Buffer.from((await build(options)).outputFiles[0].contents);
const instrumented=Buffer.from((await build({...options,plugins:[{name:'offline-render-timing',setup(builder){
  builder.onLoad({filter:/\/public\/room3d\.js$/},async({path})=>({contents:withRenderBenchmark(await readFile(path,'utf8'),faceSize),loader:'js'}));
}}]})).outputFiles[0].contents);
const directory=await mkdtemp(join(process.argv[2],'room-gpu-benchmark-'));
await writeFile(join(directory,'room3d.bundle.js'),ordinary,{flag:'wx',mode:0o600});
await writeFile(join(directory,'timing.bundle.js'),instrumented,{flag:'wx',mode:0o600});
const result=await withOfflineRoomCapture(async({capture,benchmarkFrame,benchmarkCPU,graphics})=>{
  const before=sha(await capture(benchmarkValues(0),0));
  // Warm each changing context once; retain all320 measured poses afterward.
  for(let index=0;index<320;index+=20)await benchmarkFrame(benchmarkValues(index),index/20);
  const ms=[],draws=[],beforeCPU=await benchmarkCPU(),started=performance.now();
  for(let index=0;index<320;index+=profileOnly?20:1){
    const frame=await benchmarkFrame(benchmarkValues(index),index/20);
    assert.equal(frame.gpu_completion_barrier,true,'Completed GPU measurement required');
    assert.ok(Number.isFinite(frame.points),'Complete draw counters required');
    ms.push(frame.ms);draws.push({index,calls:frame.calls,triangles:frame.triangles,points:frame.points});
    if(index===0||index===159)console.log(JSON.stringify({phase:'render-timing-advanced',frames:index+1}));
  }
  const wall=performance.now()-started,afterCPU=await benchmarkCPU(),sorted=[...ms].sort((a,b)=>a-b);
  const cpuSeconds={};
  for(const row of afterCPU){
    const before=beforeCPU.find(old=>old.id===row.id&&old.type===row.type);
    cpuSeconds[row.type]=(cpuSeconds[row.type]??0)+row.cpuTime-(before?.cpuTime??0);
  }
  const at=q=>sorted[Math.min(sorted.length-1,Math.floor(sorted.length*q))];
  assert.equal(sha(await capture(benchmarkValues(0),0)),before,'PNG export was not restored');
  let comparison=null;
  if(!profileOnly){
    const bytes=await capture(originalRoomFixture('pets'),0);await writeFile(join(directory,'comparison.rgba16'),bytes,{flag:'wx',mode:0o600});
    comparison={file:'comparison.rgba16',sha256:sha(bytes)};
  }
  const report={kind:'ambient-room-offline-gpu-render-timing',complete:true,synthetic_inputs:true,frames:ms.length,
    scene_sha256:sha(ordinary),timing_sha256:sha(instrumented),graphics,width:1920,height:1080,cube_face:faceSize,
    comparison,profile_only:profileOnly,process_cpu_seconds:cpuSeconds,draw_calls:{min:Math.min(...draws.map(row=>row.calls)),max:Math.max(...draws.map(row=>row.calls))},
    gpu_completion_barrier:true,frame_ms:{min:sorted[0],median:at(.5),p95:at(.95),p99:at(.99),max:sorted.at(-1),
      mean:ms.reduce((a,b)=>a+b)/ms.length},over_50ms:ms.filter(value=>value>50).length,
    total_wall_ms:wall,render_plus_rpc_fps:ms.length*1000/wall,png_restored:true,
    image_readback_measured:false,encoder_started:false,guest_qualified:false,live_acceptance:false,
    samples_ms:ms,draw_samples:draws,credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(directory,'timing.json'),JSON.stringify(report),{flag:'wx',mode:0o600});
  const {samples_ms,draw_samples,...summary}=report;return {directory,...summary};
},{sceneBundle:instrumented,renderBenchmark:true});
assert.equal(sha(await readFile(frozenUrl)),frozen);console.log(JSON.stringify(result));
