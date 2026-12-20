// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Mandatory CI only. No live authority, systemd, source or network operations.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {requireUnusedLiveUnit,requireRunningLiveUnit} from './live-unit-contract.mjs';
import {requireNativeBumpPolicy} from './clean-rug.mjs';
import {finishAndCloseSource} from './source-cleanup.mjs';
import {liveShutdownReserveMs} from './live-shutdown-budget.mjs';
import budget from './live-shutdown-budget.json' with {type:'json'};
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
