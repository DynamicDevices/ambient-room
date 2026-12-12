// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite real capture work, not a status watcher. Each browser retains its
// existing150s work/180s kill limits. No network except the loopback exporter.
import assert from 'node:assert/strict';
import {readFile,open,unlink,mkdtemp,writeFile} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {spawn,spawnSync} from 'node:child_process';
import {writeSync} from 'node:fs';
import {once} from 'node:events';
import {homedir} from 'node:os';
import {newLightCycle,validateLightCycle,sha} from './room-light-cycle.mjs';

const workspace=fileURLToPath(new URL('../',import.meta.url));
const proposal=join(homedir(),'.cursor/config/action-proposals/ambient-room-full-twin-renewal-20261210.json');
const verifier=join(homedir(),'.agents/skills/ops-security/scripts/action-approval-gui');
const grantSha='c3323084c8047762edea8e6c49c1264ae8de43fb089be6a0d95022d7c51ce524';
const subject='codex-thread:01a25839-c14a-7172-95fe-b57f8b25fdb4';

// Isolate each finite exporter from unrelated terminal process-group signals.
// Keep its pipes and lifetime owned here; cancellation still explicitly sends
// SIGINT to the exporter, which owns and awaits its existing browser cleanup.
export const captureChildOptions=Object.freeze({detached:true,
 stdio:Object.freeze(['ignore','pipe','pipe'])});

export function captureProgress(catalog,mode,scene){
 const expected=newLightCycle(mode,scene,catalog.graphics);
 validateLightCycle(catalog,expected);
 return catalog.phases.reduce((count,row)=>count+row.captured,0);
}

async function verifyAuthority(){
 const result=spawnSync(verifier,['--verify',proposal],{encoding:'utf8',timeout:30000});
 assert.equal(result.status,0,'Live capture grant verification failed; stop without retry');
 assert.ok(result.stdout.includes('VERIFIED_PROPOSAL_SHA256='+grantSha),'Wrong verified proposal');
 const grant=JSON.parse(await readFile(proposal,'utf8'));
 assert.equal(grant.authority.subject,subject);assert.equal(resolve(grant.resources.workspace),resolve(workspace));
 assert.equal(sha(await readFile(grant.review.path)),grant.review.sha256,'Bound review changed');
 const expiry=Date.parse(grant.authority.expires_at);
 assert.ok(Number.isFinite(expiry)&&Date.now()+180000<expiry,'Insufficient remaining signed window for a bounded browser session');
 return expiry;
}

export async function completeCycle(mode,name,bundlePath,{afterBatch=null}={}){
 assert.ok(afterBatch===null||typeof afterBatch==='function','Optional finite batch callback required');
 assert.ok(['pets','race'].includes(mode));assert.match(name,/^light-cycle-[A-Za-z0-9]+$/);
 const bundle=await readFile(bundlePath),scene=sha(bundle);
 const directory=join(workspace,'artifacts/full-room-production',name);
 const read=async()=>JSON.parse(await readFile(join(directory,'cycle.json'),'utf8'));
 let catalog=await read(),count=captureProgress(catalog,mode,scene);
 const expiry=await verifyAuthority();
 const lockPath=join(directory,'.capture-run.lock'),lock=await open(lockPath,'wx',0o600);
 let child,stopped=false,started=false,logError;
 const controller=new AbortController();
 const stop=()=>{stopped=true;controller.abort();child?.kill('SIGINT');};
 const timer=setTimeout(stop,expiry-Date.now()-180000);
 process.once('SIGINT',stop);process.once('SIGTERM',stop);
 let log;
 try{
  await lock.writeFile(JSON.stringify({pid:process.pid,subject,scene_sha256:scene,expires_at:new Date(expiry).toISOString()}));
  const run=await mkdtemp(join(directory,'capture-run-'));log=await open(join(run,'work.log'),'wx',0o600);
  const append=chunk=>{try{writeSync(log.fd,chunk);}catch(error){logError=error;stop();}};
  if(afterBatch)await afterBatch(catalog,{signal:controller.signal});
  while(!catalog.complete&&!stopped){
   await verifyAuthority();
   assert.equal(sha(await readFile(bundlePath)),scene,'Candidate changed during workload');
   const before=count;
   child=spawn(process.execPath,[join(workspace,'scripts/export-room-light-cycle.mjs'),mode,name,'--scene-bundle',bundlePath],
     {...captureChildOptions,cwd:workspace});
   const closed=once(child,'close');let output='';
   child.stderr.on('data',append);
   child.stdout.on('data',chunk=>{
    append(chunk);output+=chunk.toString();
    for(let newline=output.indexOf('\n');newline>=0;newline=output.indexOf('\n')){
     const line=output.slice(0,newline);output=output.slice(newline+1);
     try{const row=JSON.parse(line);if(!started&&row.phase==='capture-advanced'){
       started=true;console.log(JSON.stringify({...row,run,workload:'finite-full-cycle-capture'}));
     }}catch{/* Preserve full diagnostic text in the private workload log. */}
    }
   });
   const [code,signal]=await closed;child=undefined;
   if(logError)throw logError;
   if(code!==0||signal){
    const failed=await read(),saved=captureProgress(failed,mode,scene);
    await writeFile(join(run,'failure.json'),JSON.stringify({code,signal,stopped,
     saved_frames:saved,scene_sha256:scene,directory,automatic_retry:false},null,2),{flag:'wx',mode:0o600});
   }
   assert.ok(code===0&&!signal,'Capture child failed/stopped; preserve progress and do not retry');
   catalog=await read();count=captureProgress(catalog,mode,scene);
   assert.ok(count>before,'Capture made no progress; stop without another browser launch');
   if(afterBatch&&!stopped){
    await verifyAuthority();
    assert.equal(sha(await readFile(bundlePath)),scene,'Candidate changed before batch compaction');
    await afterBatch(catalog,{signal:controller.signal});
   }
  }
  const result={complete:catalog.complete,stopped,scene_sha256:scene,directory,
    captured_frames:count,required_frames:320*40,qualified_renderer:false,live_deployment:false};
  await writeFile(join(run,'result.json'),JSON.stringify(result,null,2),{flag:'wx',mode:0o600});
  console.log(JSON.stringify(result));return result;
 }finally{
  clearTimeout(timer);process.removeListener('SIGINT',stop);process.removeListener('SIGTERM',stop);
  child?.kill('SIGINT');await log?.close();await lock.close();await unlink(lockPath);
 }
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 assert.equal(process.argv.length,5,'Usage: complete-room-light-cycle.mjs pets|race light-cycle-DIRECTORY CANDIDATE_BUNDLE');
 await completeCycle(process.argv[2],process.argv[3],resolve(process.argv[4]));
}
