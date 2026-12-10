// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Original model-only fixtures. This is not a live-state catalogue or sender.
import assert from 'node:assert/strict';
import {readFile,mkdir,mkdtemp,writeFile,rename,lstat} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {ROOM_LOOP_SECONDS,ROOM_LOOP_FPS} from '../public/room-animation.js';
import {originalRoomFixture} from './room-export-fixtures.mjs';

const [mode,resume]=process.argv.slice(2);
if(!['pets','race'].includes(mode)||process.argv.length>4||resume&&!/^animation-[A-Za-z0-9]+$/.test(resume))throw Error('Usage: export-room-animation.mjs pets|race [animation-directory-basename]');
const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
await mkdir(parent,{recursive:true});
const directory=resume?join(parent,resume):await mkdtemp(join(parent,'animation-'));
const info=await lstat(directory);assert.ok(info.isDirectory()&&!info.isSymbolicLink());
const active=originalRoomFixture(mode);
const baseline=active.map(row=>{
  const replacement=({'panda.presence':'absent','riley.presence':'absent','printers.a1':'idle','printers.h2c':'idle','outside.weather':'clear','heating.demand':'off'})[row.channel];
  if(replacement===undefined)return row;
  const {progress,...base}=row;return {...base,value:replacement};
});
const capturePath=join(directory,'capture.json');
await withOfflineRoomCapture(async({capture,sceneSha256,graphics})=>{
  const initial={schema:1,synthetic_fixture:true,complete:false,case:mode,scene_sha256:sceneSha256,graphics,
    width:1920,height:1080,exposure:1.05,fps:ROOM_LOOP_FPS,frames:ROOM_LOOP_SECONDS*ROOM_LOOP_FPS,
    active,baseline,background:null,completed:[]};
  let manifest=initial;
  if(resume){
    manifest=JSON.parse(await readFile(capturePath,'utf8'));
    assert.deepEqual({...manifest,background:null,completed:[],complete:false},initial,'Source/backend/fixture changed; cannot resume');
    assert.equal(manifest.complete,false,'Export already complete; use existing artifacts');
    const seen=new Set();
    for(const entry of manifest.completed){
      assert.ok(Number.isInteger(entry.index)&&entry.index>=0&&entry.index<manifest.frames&&!seen.has(entry.index));seen.add(entry.index);
      assert.equal(entry.file,`frame-${entry.index}.json`);
      const path=join(directory,entry.file);assert.equal((await lstat(path)).isSymbolicLink(),false);
      const bytes=await readFile(path);assert.equal(createHash('sha256').update(bytes).digest('hex'),entry.sha256);
      const frame=JSON.parse(bytes),payloadPath=join(directory,`frame-${entry.index}.zlib`);
      assert.equal(frame.payload.file,`frame-${entry.index}.zlib`);
      assert.equal((await lstat(payloadPath)).isSymbolicLink(),false);
      assert.equal(createHash('sha256').update(await readFile(payloadPath)).digest('hex'),frame.payload.sha256);
    }
  }
  const checkpoint=async()=>{
    await writeFile(join(directory,'progress.json'),JSON.stringify(manifest));
    await rename(join(directory,'progress.json'),capturePath);
  };
  await checkpoint();
  const pack=(index,bytes)=>{
    const result=spawnSync('/usr/bin/python3',[fileURLToPath(new URL('pack-room-animation-frame.py',import.meta.url)),directory,String(index)],
      {input:bytes,encoding:'utf8',timeout:15000,maxBuffer:4096});
    if(result.error||result.status!==0)throw Error(`Frame pack failed: ${result.error?.message??result.stderr.slice(-2000)}`);
    return JSON.parse(result.stdout);
  };
  const background=pack('background',await capture(baseline,0));
  if(manifest.background)assert.deepEqual(background,manifest.background,'New browser changed background; refusing mixed assets');
  manifest.background=background;await checkpoint();
  const done=new Set(manifest.completed.map(row=>row.index));
  const missing=Array.from({length:manifest.frames},(_,index)=>index).filter(index=>!done.has(index));
  // Observed hardware export~.9s/frame;120frames leaves startup/packing room
  // inside the unchanged180s browser deadline. Checkpoint before150s as well.
  const started=Date.now();let exported=0;
  for(const index of missing.slice(0,120)){
    if(Date.now()-started>150000)break;
    const entry=pack(index,await capture(active,index/manifest.fps));
    manifest.completed.push(entry);await checkpoint();exported++;
  }
  manifest.completed.sort((a,b)=>a.index-b.index);
  manifest.complete=manifest.completed.length===manifest.frames;
  await checkpoint();
  console.log(JSON.stringify({synthetic_fixture:true,directory,case:mode,exported,completed:manifest.completed.length,
    frames:manifest.frames,complete:manifest.complete,compressed_frame_bytes:manifest.completed.reduce((sum,row)=>sum+row.compressed_bytes,0)}));
});
