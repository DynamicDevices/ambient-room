// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite source-bound synthetic diagnostic, not a live asset catalogue.
import assert from 'node:assert/strict';
import {readFile,mkdir,mkdtemp,writeFile,rename,lstat} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lightInteractionCases} from './room-light-fixtures.mjs';

export async function exportJointLightCapture(mode,{resume,seconds,session,deadline=Date.now()+150000,acceptComplete=false,onCheckpoint=async()=>{}}={}){
if(!['pets','race'].includes(mode)||resume&&!/^joint-light-[A-Za-z0-9]+$/.test(resume)
  ||!Number.isFinite(deadline)||typeof acceptComplete!=='boolean'||typeof onCheckpoint!=='function')throw Error('Bounded original capture options required');
const design=lightInteractionCases(mode,seconds);
const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
await mkdir(parent,{recursive:true});
const directory=resume?join(parent,resume):await mkdtemp(join(parent,'joint-light-'));
assert.ok(!(await lstat(directory)).isSymbolicLink());
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const stripBytes=32*1920*4*2;
const hashes=bytes=>Array.from({length:Math.ceil(1080/32)},(_,index)=>sha(bytes.subarray(index*stripBytes,(index+1)*stripBytes)));
const work=async({capture,sceneSha256,graphics})=>{
  const initial={schema:1,kind:'ambient-room-joint-light-proof',synthetic_fixture:true,complete:false,
    case:mode,scene_sha256:sceneSha256,graphics,width:1920,height:1080,exposure:1.05,strip_rows:32,
    ...design,completed:[]};
  let manifest=initial;
  let saved;
  const summary=()=>({synthetic_fixture:true,directory,case:mode,completed:manifest.completed.length,frames:design.rows.length,complete:manifest.complete});
  if(resume){
    saved=await readFile(join(directory,'capture.json'));
    manifest=JSON.parse(saved.toString('utf8'));
    assert.deepEqual({...manifest,completed:[],complete:false},initial,'Context/backend/source changed');
    assert.ok(typeof manifest.complete==='boolean'&&(!manifest.complete||acceptComplete),'Complete diagnostic already saved');
    const seen=new Set();
    for(const entry of manifest.completed){
      assert.deepEqual(Object.keys(entry).sort(),['file','index','sha256','strips']);
      assert.ok(Number.isInteger(entry.index)&&entry.index>=0&&entry.index<design.rows.length&&!seen.has(entry.index));seen.add(entry.index);
      assert.equal(entry.file,`frame-${entry.index}.rgba16`);
      const path=join(directory,entry.file);assert.equal((await lstat(path)).isSymbolicLink(),false);
      const bytes=await readFile(path);assert.equal(bytes.length,1920*1080*4*2);
      assert.equal(sha(bytes),entry.sha256);assert.deepEqual(hashes(bytes),entry.strips);
    }
    if(manifest.complete){
      assert.equal(manifest.completed.length,design.rows.length);
      await onCheckpoint({...summary(),seconds:design.seconds,capture_sha256:sha(saved)});
      return summary();
    }
  }
  const checkpoint=async()=>{
    const payload=Buffer.from(JSON.stringify(manifest));
    const temporary=join(directory,`progress-${randomUUID()}.json`);
    await writeFile(temporary,payload,{flag:'wx',mode:0o600});
    await rename(temporary,join(directory,'capture.json'));
    await onCheckpoint({...summary(),seconds:design.seconds,capture_sha256:sha(payload)});
  };
  await checkpoint();
  const done=new Set(manifest.completed.map(row=>row.index));
  for(const [index,row]of design.rows.entries()){
    if(done.has(index))continue;
    if(Date.now()>deadline)break;
    const bytes=await capture(row.values,design.seconds),path=join(directory,`frame-${index}.rgba16`);
    assert.equal(bytes.length,1920*1080*4*2);
    try{await writeFile(path,bytes,{flag:'wx'});}catch(error){
      if(error.code!=='EEXIST')throw error;
      assert.equal((await lstat(path)).isSymbolicLink(),false);assert.deepEqual(await readFile(path),bytes,'Existing frame differs');
    }
    manifest.completed.push({index,file:`frame-${index}.rgba16`,sha256:sha(bytes),strips:hashes(bytes)});
    await checkpoint();
  }
  manifest.completed.sort((a,b)=>a.index-b.index);manifest.complete=manifest.completed.length===design.rows.length;
  await checkpoint();
  return summary();
};
return session?work(session):withOfflineRoomCapture(work);
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const args=process.argv.slice(2),phaseIndex=args.indexOf('--seconds');
  let seconds;
  if(phaseIndex>=0){
    const text=args[phaseIndex+1];
    if(typeof text!=='string'||!/^(?:0|[1-9]\d*)(?:\.\d+)?$/.test(text))throw Error('Numeric --seconds value required');
    seconds=Number(text);args.splice(phaseIndex,2);
  }
  const [mode,resume]=args;
  if(args.length>2)throw Error('Usage: export-room-light-interactions.mjs pets|race [joint-light-directory] [--seconds phase]');
  console.log(JSON.stringify(await exportJointLightCapture(mode,{resume,seconds})));
}
