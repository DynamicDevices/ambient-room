// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// ONE exact signed finite live workload; never a qualification/retry loop.
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {verifyLiveProduction} from './live-production-authority.mjs';
import {processProof,sha} from './guarded-unit.mjs';
import {withNativeSceneWorker} from './native-worker-client.mjs';
import {sourceConnection,verifySourceWindow} from './local-source-connection.mjs';
import {localFrameWindow} from './local-frame-window.mjs';
import {finishAndCloseSource,readSourceCleanup} from './source-cleanup.mjs';
import {playerSnapshot} from '../../public/room-player-display.js';
import {deadlineSignal} from './finite-io.mjs';
import {readBroadcastAttempt} from './broadcast-attempt.mjs';
import {startupGate} from './startup-gate.mjs';
import {liveWorkWindowMs} from './live-shutdown-budget.mjs';
import {qualificationLimits,frameDurationUs} from '../../scripts/browser-room-transport.mjs';
process.umask(0o077);
const configuration=process.argv[2],selected=await verifyLiveProduction(configuration);
const {grant,trial,config,digest}=selected,out=config.output;
const limits=qualificationLimits(config.mode),fps=1000000/frameDurationUs(config.mode);
const preImport=JSON.parse(await readFile(config.live_launcher.receipt));
assert.equal(preImport.proposal_sha256,digest);assert.equal(preImport.controller_pid,process.pid);
assert.equal(preImport.controller_sha256,config.sources[import.meta.filename]);assert.equal(preImport.verified_before_imports,true);
assert.equal(preImport.studio_preflight_verified,true);assert.equal(preImport.studio_preflight_sha256,trial.studio_preflight.sha256);
assert.equal(preImport.public_credit_verified,false);assert.equal(preImport.event_id,trial.destination.event_id);assert.equal(preImport.channel_id,trial.destination.channel_id);
assert(Number.isFinite(preImport.studio_readback_at)&&Date.now()/1000>=preImport.studio_readback_at&&Date.now()/1000-preImport.studio_readback_at<=150,'Fresh actual Studio readback required');
liveWorkWindowMs(selected.cutoffMonoMs,Number(process.hrtime.bigint()/1000n)/1000,trial.unit.stop_seconds);
assert.equal(configuration,out+'/worker-config.json');
assert.equal(trial.controller.path,import.meta.filename);assert.equal(trial.controller.sha256,sha(await readFile(import.meta.filename)));
const result={schema:1,complete:false,broadcast_attempted:null,viewer_playback_verified:false,listener_acceptance:false,
 sustained_media_complete:false,finite_stop_requested:false,source_cleanup:false,
 proposal_sha256:digest,output:out,frames:0,channel_id:trial.destination.channel_id,event_id:trial.destination.event_id};
const save=(name,value)=>writeFile(out+'/'+name,JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
const cancellation=new AbortController(),signal=cancellation.signal;
const cleanup=deadlineSignal(selected.cutoffMonoMs);
let source,workerIdentity,localSenderIdentity,abortError;
const stop=(reason='operator-stop')=>{
 result.finite_stop_requested=true;result.stop_reason??=reason;
 abortError??=Error('Finite live stop requested');
 cancellation.abort(abortError);
};
const interrupt=()=>stop('operator-stop');
process.once('SIGINT',interrupt);process.once('SIGTERM',interrupt);
// Reserve the complete sequential shutdown path inside the absolute cutoff. This
// intentional finite trial stop is NOT a full configured-profile qualification.
const cutoff=setTimeout(()=>{result.shutdown_reserve_started=true;stop('work-window-elapsed');},liveWorkWindowMs(selected.cutoffMonoMs,Number(process.hrtime.bigint()/1000n)/1000,trial.unit.stop_seconds));
const startup=startupGate(Math.min(Number(process.hrtime.bigint()/1000n)/1000+150000,Number(BigInt(config.live_startup_deadline_us))/1000),()=>stop('startup-deadline'));
try{
 // The source observation uses the original admitted read-only observer and
 // credential boundary. No activation/guard/installation is replayed.
  result.source_window=await verifySourceWindow(grant,{signal,cutoffUtc:trial.cutoff_utc,stopSeconds:trial.unit.stop_seconds});
 const staged=await readFile(out+'/stage-request.private.json');
 assert.deepEqual(trial.source_stage_request,{path:out+'/stage-request.private.json',sha256:sha(staged)});
 source=await sourceConnection(out,{signal,cleanupSignal:cleanup.signal});result.source_registration=source.remote;
 const audio=JSON.parse(await readFile(config.media_stage+'/results/audio.json'));
 result.execution=await withNativeSceneWorker({out,signal,cleanupSignal:cleanup.signal,onReady:async({identity})=>{
  workerIdentity=identity;signal.throwIfAborted();
  // This potentially slow signature/closure/process verification must finish
  // BEFORE begin establishes media cadence or the writer opens RTMPS.
  await verifyLiveProduction(configuration,{phase:'supervisor',invocation:identity.state.InvocationID,signal});
  const local=JSON.parse(await readFile(out+'/local-admission-process.json'));
  const py=grant.resources.local_media_placement.installed_pyav.python;
  await processProof(local.pid,py.path,py.sha256);
  const cgroup=await readFile('/proc/'+local.pid+'/cgroup','utf8');
  assert(cgroup.split('\n').includes('0::'+identity.state.ControlGroup));
  localSenderIdentity=local;signal.throwIfAborted();
  await save('live-preflight.json',{validated:true,proposal_sha256:digest,controller_pid:process.pid,worker:identity,local_sender:local,transmission_started:false});
 }},async encoder=>{
  if(abortError)throw abortError;source.feed.current();
  const origin=process.hrtime.bigint()/1000n;
  await encoder.begin({originUs:origin,clock:source.clock,rendererBindingSha256:config.renderer_binding_sha256});
  startup.begun();
   await localFrameWindow({total:limits.frames,submit:async index=>{
   if(abortError)throw abortError;
   const state=source.feed.current(),snapshot=JSON.parse(state.payload),music=snapshot.records.find(r=>r.channel==='monitors.soldering').value==='music';
    // Audio meters remain measured at20Hz; select by MEDIA time, not video index.
    const playback=music?playerSnapshot({playlist:[{id:'after-the-workbench',title:'After the Workbench',durationSeconds:audio.duration_seconds}],positionSeconds:(index/fps)%audio.duration_seconds,playing:true,levels:audio.levels[index*20/fps]}):null;
   return encoder.frame(state.payload,playback);
  },onAccepted:async(frame,index)=>{
   source.feed.current();assert(frame.local_ack);await encoder.targetAck(frame.local_ack);
   result.frames=index+1;result.max_local_lag_ms=Math.max(result.max_local_lag_ms??0,frame.local_ack.lag_ms);
   if(index===0){
    // Report the real first ACK; expensive authority/process checks already
    // completed before begin. This is not viewer or listening acceptance.
    await save('live-startup.json',{validated:true,proposal_sha256:digest,controller_pid:process.pid,worker:encoder.identity,
     local_sender:localSenderIdentity,source:source.remote,clock:source.clock,first_ack:frame.local_ack,
     viewer_playback_verified:false,listener_acceptance:false});
    console.log(JSON.stringify({phase:'first-live-packet-accepted',output:out,event_id:trial.destination.event_id,
     viewer_url:'https://www.youtube.com/watch?v='+trial.destination.event_id,viewer_playback_verified:false}));
   }
  }});
  return encoder.finish();
 });
 result.complete=true;result.sustained_media_complete=true;
}catch(error){
 // Source/codec/library errors can carry private values. Keep fixed phase and
 // numeric progress only; detailed native diagnostics have their own bounded
 // private artifacts and must never contain a credential-bearing URL.
 result.complete=false;result.stopped=true;result.error='refused-or-stopped';
 result.absolute_cutoff_reached=Date.now()>=Date.parse(trial.cutoff_utc);
}finally{
 clearTimeout(cutoff);startup.close();process.removeListener('SIGINT',interrupt);process.removeListener('SIGTERM',interrupt);
 try{
  const native=JSON.parse(await readFile(out+'/live-shared-native-worker-result.json'));
  result.native_cleanup=native.unit===trial.unit.name&&native.proposal_sha256===digest&&native.cleanup_accepted===true;
 }catch{result.native_cleanup=false;}
 if(!result.native_cleanup)result.complete=false;
 if(source)try{
  const ending=await finishAndCloseSource(source,result.complete);
  if(ending.value)result.source=ending.value;
  result.source_finalisation_ok=ending.finish_ok;
  result.source_finalisation_attempted=ending.finish_attempted;
  assert(ending.cleanup_ok,'Source cleanup failed');
  if(!ending.finish_ok)result.complete=false;
 }catch{result.complete=false;}
 // Startup can throw before assigning source even after its owned cleanup
 // succeeded. Recover that exact reserved-stage receipt, never omit the field.
 try{
  const registration=JSON.parse(await readFile(out+'/stage-request.private.json')).registration;
  result.source_cleanup=await readSourceCleanup(out,registration);
 }catch{result.source_cleanup=false;}
 if(!result.source_cleanup)result.complete=false;
 result.broadcast_attempted=await readBroadcastAttempt(out,{digest,unit:trial.unit.name,eventId:trial.destination.event_id});
 if(result.broadcast_attempted!==true)result.complete=false;
 result.acknowledged_frames=result.frames;
 cleanup.close();result.absolute_cutoff_reached=Date.now()>=Date.parse(trial.cutoff_utc);result.finished_at=new Date().toISOString();await save('live-result.json',result);
}
console.log(JSON.stringify({output:out,complete:result.complete,frames:result.frames,broadcast_attempted:result.broadcast_attempted,
 viewer_playback_verified:false,source_cleanup:result.source_cleanup??false}));
process.exitCode=result.complete?0:1;
