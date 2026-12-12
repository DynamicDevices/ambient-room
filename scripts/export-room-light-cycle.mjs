// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// One bounded native-GPU session per invocation, never an agent watcher.
import assert from 'node:assert/strict';
import {constants} from 'node:fs';
import {open,mkdir,mkdtemp,lstat,readFile,writeFile,rename} from 'node:fs/promises';
import {join,basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomUUID} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {exportJointLightCapture} from './export-room-light-interactions.mjs';
import {newLightCycle,validateLightCycle,validateCaptureAdvance,sha} from './room-light-cycle.mjs';
import {captureStopControl} from './capture-stop.mjs';

const args=process.argv.slice(2),seeds=[];
const candidateIndex=args.indexOf('--scene-bundle');
let sceneBundle;
if(candidateIndex>=0){
  const path=args[candidateIndex+1];
  assert.ok(typeof path==='string'&&path.length>0,'Explicit candidate bundle path required');
  const info=await lstat(path);assert.ok(info.isFile()&&!info.isSymbolicLink(),'Regular candidate bundle required');
  sceneBundle=await readFile(path);assert.ok(sceneBundle.length>0,'Nonempty candidate bundle required');
  args.splice(candidateIndex,2);
}
const timingIndex=args.indexOf('--timings'),timings=timingIndex>=0?{frames:0,render_ms:0,reply_and_decode_ms:0,host_decode_ms:0,first:null}:null;
if(timingIndex>=0)args.splice(timingIndex,1);
for(let index=args.indexOf('--seed');index>=0;index=args.indexOf('--seed')){
  const seed=args[index+1];
  assert.ok(typeof seed==='string'&&/^joint-light-[A-Za-z0-9]+$/.test(seed),'Exact seed directory required');
  seeds.push(seed);args.splice(index,2);
}
const [mode,resume]=args;
assert.ok(['pets','race'].includes(mode)&&args.length<=2&&(!resume||/^light-cycle-[A-Za-z0-9]+$/.test(resume)));
assert.ok(!resume||seeds.length===0,'Seeds belong to initial creation, not resume');
assert.equal(new Set(seeds).size,seeds.length);
const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
await mkdir(parent,{recursive:true});
const directory=resume?join(parent,resume):await mkdtemp(join(parent,'light-cycle-'));
const info=await lstat(directory);assert.ok(info.isDirectory()&&!info.isSymbolicLink());
async function readRegular(path){
  const handle=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
  try{
    const info=await handle.stat();assert.ok(info.isFile()&&info.size<=1024*1024);
    const data=Buffer.alloc(info.size+1);let offset=0;
    while(offset<data.length){const {bytesRead}=await handle.read(data,offset,data.length-offset,null);if(!bytesRead)break;offset+=bytesRead;}
    assert.equal(offset,info.size,'Metadata size changed');
    return data.subarray(0,offset);
  }finally{await handle.close();}
}
async function captureMetadata(name){
  assert.match(name,/^joint-light-[A-Za-z0-9]+$/);
  const info=await lstat(join(parent,name));assert.ok(info.isDirectory()&&!info.isSymbolicLink());
  return readRegular(join(parent,name,'capture.json'));
}
const deadline=Date.now()+150000;
const stop=captureStopControl();
let startupReported=false;
try{
await withOfflineRoomCapture(async session=>{
  const expected=newLightCycle(mode,session.sceneSha256,session.graphics);
  let catalog=resume?JSON.parse((await readRegular(join(directory,'cycle.json'))).toString('utf8')):structuredClone(expected);
  validateLightCycle(catalog,expected);
  assert.equal(catalog.complete,false,'Completed cycle already saved; reuse it');
  for(const phase of catalog.phases){
    const payload=await captureMetadata(phase.directory);
    validateCaptureAdvance(phase,payload);
  }
  const save=async()=>{
    catalog.phases.sort((a,b)=>a.index-b.index);
    catalog.complete=catalog.phases.length===320&&catalog.phases.every(row=>row.complete);
    validateLightCycle(catalog,expected);
    const temporary=join(directory,`cycle-${randomUUID()}.tmp`);
    await writeFile(temporary,JSON.stringify(catalog),{flag:'wx',mode:0o600});
    await rename(temporary,join(directory,'cycle.json'));
  };
  await save();
  const capture=async(index,resume)=>exportJointLightCapture(mode,{seconds:index/20,resume,session,deadline,acceptComplete:true,
    onCheckpoint:async progress=>{
      const previous=catalog.phases.find(row=>row.index===index);
      const record={index,seconds:index/20,directory:basename(progress.directory),capture_sha256:progress.capture_sha256,
        captured:progress.completed,complete:progress.complete};
      const position=catalog.phases.findIndex(row=>row.index===index);
      if(position<0)catalog.phases.push(record);else catalog.phases[position]=record;
      await save();
      if(!startupReported&&progress.completed>(previous?.captured??0)){
        startupReported=true;
        console.log(JSON.stringify({phase:'capture-advanced',directory,index,captured:progress.completed,
          scene_sha256:session.sceneSha256,capture_sha256:progress.capture_sha256}));
      }
    }});
  for(const seed of seeds){
    if(stop.signal.aborted)break;
    const manifest=JSON.parse((await captureMetadata(seed)).toString('utf8'));
    assert.ok(manifest.complete===true&&manifest.completed?.length===40,'Only completed captures may seed a cycle');
    const index=Math.round(manifest.seconds*20);
    assert.ok(manifest.seconds===index/20&&!catalog.phases.some(row=>row.index===index),'Duplicate or off-grid seed');
    await capture(index,seed);
  }
  const pending=catalog.phases.find(row=>!row.complete);
  if(pending&&Date.now()<deadline&&!stop.signal.aborted)await capture(pending.index,pending.directory);
  for(let index=0;index<320&&Date.now()<deadline&&!stop.signal.aborted;index++){
    if(catalog.phases.some(row=>row.index===index))continue;
    const result=await capture(index);
    if(!result.complete)break;
  }
  await save();
  if(!stop.signal.aborted)console.log(JSON.stringify({synthetic_fixture:true,directory,complete:catalog.complete,
    captured_phases:catalog.phases.filter(row=>row.complete).length,required_phases:320,
    partial:catalog.phases.filter(row=>!row.complete).map(({index,captured})=>({index,captured})),
    catalogue_sha256:sha(await readRegular(join(directory,'cycle.json')))}));
},{signal:stop.signal,sceneBundle,onTiming:timings?sample=>{
  timings.frames++;
  for(const key of ['render_ms','reply_and_decode_ms','host_decode_ms'])timings[key]+=sample[key];
  timings.first??=sample;
}:undefined});
if(timings?.frames){
  const {frames,first}=timings;
  console.log(JSON.stringify({phase:'capture-timings',frames,first,
    warm_frames:frames-1,warm_mean_ms:Object.fromEntries(['render_ms','reply_and_decode_ms','host_decode_ms'].map(key=>
      [key,frames>1?(timings[key]-first[key])/(frames-1):null]))}));
}
}catch(error){
  if(!stop.signal.aborted||error.name!=='AbortError')throw error;
  const receipt={schema:1,interrupted:true,signal:stop.reason,directory,browser_cleanup_completed:true,
    recorded_at:new Date().toISOString()};
  const path=join(directory,`stop-${randomUUID()}.json`);
  await writeFile(path,JSON.stringify(receipt),{flag:'wx',mode:0o600});
  console.log(JSON.stringify({...receipt,receipt:path}));
  process.exitCode=stop.reason==='SIGINT'?130:143;
}finally{stop.dispose();}
