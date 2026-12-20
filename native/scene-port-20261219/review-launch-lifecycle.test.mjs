// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Mandatory CI only. No live authority, systemd, source or network operations.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,mkdtemp,mkdir,writeFile} from 'node:fs/promises';
import {dirname,resolve,join} from 'node:path';
import {tmpdir} from 'node:os';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {requireUnusedLiveUnit,requireRunningLiveUnit} from './live-unit-contract.mjs';
import {requireNativeBumpPolicy} from './clean-rug.mjs';
import {finishAndCloseSource,closeSourceTransport} from './source-cleanup.mjs';
import {WORKTREE_INPUTS,bindWorkerWorktree,retainedWorkerSources} from './prepare-native-worker.mjs';
import {liveShutdownReserveMs} from './live-shutdown-budget.mjs';
import budget from './live-shutdown-budget.json' with {type:'json'};
test('preparation binds worktree import dependencies without private helper files',async()=>{
 const root=await mkdtemp(join(tmpdir(),'ambient-worker-closure-ci-'));
 const privateRoot=root+'/absent-private';
 const prior={
  [privateRoot+'/four-reply-inbox-20261218.mjs']:'old',
  [privateRoot+'/four-frame-batch-window-20261218.mjs']:'old',
  '/retained/source.cpp':'retained'
 };
 const sources=retainedWorkerSources(prior,privateRoot);
 assert.deepEqual(sources,{'/retained/source.cpp':'retained'});assert.equal(Object.keys(prior).length,3);
 for(const name of WORKTREE_INPUTS){const path=root+'/'+name;await mkdir(dirname(path),{recursive:true});await writeFile(path,name);}
 await bindWorkerWorktree(sources,root);
 for(const name of WORKTREE_INPUTS)assert.match(sources[root+'/'+name],/^[a-f0-9]{64}$/);
 assert(WORKTREE_INPUTS.includes('package.json')&&WORKTREE_INPUTS.includes('public/room-state.js'));
 // Independently check the actual imported worktree modules, not the archived
 // scene tree. A newly added relative dependency must invalidate this closure.
 const work=new URL('../../',import.meta.url).pathname.replace(/\/$/,'');
 const actual={};await bindWorkerWorktree(actual,work);
 for(const name of WORKTREE_INPUTS.filter(n=>/\.m?js$/.test(n))){
  const path=work+'/'+name,text=await readFile(path,'utf8');
  for(const match of text.matchAll(/\b(?:import|export)\s+(?:[^;'"\n]*?\s+from\s*)?['"]([^'"]+)['"]/g)){
   if(match[1].startsWith('.'))assert(actual[resolve(dirname(path),match[1])],'Unbound dependency '+match[1]);
   else assert(match[1].startsWith('node:'),'Unbound package dependency '+match[1]);
  }
 }
});
test('a source-complete packet followed by finish failure still reaps the local transport',async()=>{
 const child=spawn(process.execPath,['-e',"process.on('SIGTERM',()=>{});process.stdout.write('READY');setInterval(()=>{},1000)"],{stdio:['pipe','pipe','pipe']});
 const stopped=once(child,'close');stopped.catch(()=>{});
 try{
  await once(child.stdout,'data',{signal:AbortSignal.timeout(3000)});
  const result=await finishAndCloseSource({
   async finish(){throw Error('source_complete accepted, transport closure timed out');},
   async close(){await closeSourceTransport(child);}
  },true);
  await stopped;assert.equal(result.finish_ok,false);assert.equal(result.cleanup_ok,true);
  assert.equal(child.signalCode,'SIGKILL');await closeSourceTransport(child);
 }finally{await closeSourceTransport(child);}
});
test('real finish/close orchestration fits both worst-case sequential paths',async()=>{
 for(const complete of [true,false]){
  const cutoff=600000;let now=cutoff-liveShutdownReserveMs(10),closed=false;
  const operation=key=>{now+=budget[key];assert(now<cutoff);};
  operation('worker_stop_ms');operation('worker_show_ms');
  const result=await finishAndCloseSource({
   async finish(){operation('source_finish_ms');if(!complete)throw Error('bounded finish refusal');
    operation('source_verify_ms');operation('source_read_ms');operation('source_read_ms');return {complete:true};},
   async close(){closed=true;operation('source_verify_ms');operation('source_stop_ms');if(!complete)operation('source_read_ms');}
  },true);
  assert(closed&&result.cleanup_ok);assert.equal(result.finish_ok,complete);
  assert(now+budget.reap_margin_ms<=cutoff);
 }
});
test('one launch separates outside preflight, inside worker, and outside startup readback',()=>{
 const name='ambient-room-native-live-ci.service',invocation='a'.repeat(32);
 const unused={LoadState:'not-found',ActiveState:'inactive',MainPID:'0',ControlGroup:'',InvocationID:''};
 const unit={name,properties:{ActiveState:'active',SubState:'running',MemoryMax:'536870912'}};
 const running={...unit.properties,MainPID:'123',ControlGroup:'/user.slice/'+name,InvocationID:invocation};
 requireUnusedLiveUnit(unused);
 requireRunningLiveUnit(running,unit,{insideUnit:true,cgroup:'0::'+running.ControlGroup+'\n'});
 requireRunningLiveUnit(running,unit,{invocation});
 assert.throws(()=>requireUnusedLiveUnit({...unused,...running,LoadState:'loaded'}));
 assert.throws(()=>requireRunningLiveUnit(running,unit,{insideUnit:true,cgroup:'0::/outside'}));
 assert.throws(()=>requireRunningLiveUnit(running,unit,{invocation:'b'.repeat(32)}));
 assert.throws(()=>requireRunningLiveUnit({...running,MemoryMax:'infinity'},unit,{invocation}));
 assert.throws(()=>requireRunningLiveUnit({...running,ActiveState:'inactive'},unit,{invocation}));
});
test('real launch call sites use the appropriate verification phase',async()=>{
 const text=name=>readFile(new URL(name,import.meta.url),'utf8');
 assert.match(await text('./run-native-live-trial.mjs'),/phase:'supervisor',invocation:encoder.identity.state.InvocationID/);
 assert.match(await text('./native-scene-worker.mjs'),/insideUnit:true/);
 assert.match(await text('./guarded-unit.mjs'),/production=await verifyLiveProduction\(args\[2\],\{signal\}\)/);
 assert.match(await text('./live-production-authority.mjs'),/phase='pre-launch'/);
});
test('only the explicitly accepted clean rug may override its old bump map',()=>{
 const map={},rug={name:'rugFlatBacking',parent:{name:'bayWindowRug'}};
 assert.equal(requireNativeBumpPolicy(rug,{map,bumpMap:map,bumpScale:.002}),'accepted-clean-rug-override');
 assert.equal(requireNativeBumpPolicy({},{}),'none');
 assert.throws(()=>requireNativeBumpPolicy({name:'other'}, {map,bumpMap:map,bumpScale:.002}));
 assert.throws(()=>requireNativeBumpPolicy(rug,{map,bumpMap:{},bumpScale:.002}));
 assert.throws(()=>requireNativeBumpPolicy(rug,{map,bumpMap:map,bumpScale:.02}));
});
