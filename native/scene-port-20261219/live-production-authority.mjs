// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Select a complete EXACT production grant. Never derive broadcast rights from
// the development grant, a configuration flag, a GUI click or a cached verdict.
import assert from 'node:assert/strict';
import {readFile,lstat} from 'node:fs/promises';
import {runCommand} from './finite-io.mjs';
import {createHash} from 'node:crypto';
import {hostname,userInfo} from 'node:os';
import {liveDeadlines} from './live-deadline.mjs';
import {requireContainedPath} from './contained-path.mjs';
import {verifierEnvironment} from './verifier-environment.mjs';
import {requireSourceWindow} from './source-window.mjs';
import {requireUnusedLiveUnit,requireRunningLiveUnit,requireCleanLiveEnvironment,liveCpuContract} from './live-unit-contract.mjs';
import {authorityVerifier as verifier,proposalDirectory} from './runtime-selection.mjs';
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
export function requireSignedCa(trial,sources){
 assert.equal(trial.ca_file?.path,'/etc/ssl/certs/ca-certificates.crt');
 assert(/^[a-f0-9]{64}$/.test(trial.ca_file.sha256),'CA bytes must be explicitly signed');
 assert.equal(sources[trial.ca_file.path],trial.ca_file.sha256,'CA must be in the signed source closure');
}
export async function verifyLiveProduction(configPath,{phase='pre-launch',insideUnit=false,invocation=null,signal}={}){
 if(insideUnit)phase='in-unit';
 assert(['pre-launch','in-unit','supervisor'].includes(phase));
 signal?.throwIfAborted();
 const info=await lstat(configPath);assert(info.isFile()&&info.size<=1048576);
 const raw=await readFile(configPath),config=JSON.parse(raw),path=config.live_production?.proposal;
 requireContainedPath(path,proposalDirectory);
 const before=await readFile(path);assert(before.length<=1048576);
 const v=await runCommand(verifier,['--verify',path],{signal,timeout:20000,maxBuffer:4096,env:verifierEnvironment()});assert.equal(v.status,0,'Exact production signature required');
 const digest=v.stdout.toString().match(/^VERIFIED_PROPOSAL_SHA256=([0-9a-f]{64})$/m)?.[1];assert(digest);
 assert((await readFile(path)).equals(before),'Proposal changed after verification');
 const canonical=await runCommand('/usr/bin/jq',['-S','.proposal_sha256="'+('0'.repeat(64))+'"'],{signal,input:before,timeout:5000,maxBuffer:1048576});
 assert.equal(canonical.status,0);assert.equal(hash(canonical.stdout),digest);
 const grant=JSON.parse(before),trial=grant.resources.native_live_trial;
 const subject=config.execution_subject;assert(/^codex-thread:[a-f0-9-]+$/.test(subject));
 assert.equal(grant.proposal_sha256,digest);assert.equal(grant.authority.subject,subject);
 assert.equal(grant.authority.signature_namespace,'briar-ambient-native-live-trial');
 assert.deepEqual(trial.actor,{host:hostname(),user:userInfo().username,uid:process.getuid(),subject});
 assert.deepEqual(trial.configuration,{path:configPath,sha256:hash(raw)});
 assert.deepEqual(trial.source_closure,config.sources);
 assert.deepEqual(trial.launcher,config.live_launcher,'Signed pre-import launcher required');
 for(const path of [trial.launcher.path,trial.launcher.controller,trial.launcher.node])assert(/^[a-f0-9]{64}$/.test(config.sources[path]??''));
 assert.equal(trial.maximum_seconds_including_shutdown,600);assert.equal(trial.automatic_restart,false);
 assert.equal(trial.source_review_and_required_ci_passed,true);assert.equal(trial.protected_integration_complete,true);
 assert.equal(trial.network_change_approved,true);assert(trial.posture_review?.path&&trial.posture_review.sha256);
 assert.equal(trial.destination.ingestion_host,'a.rtmps.youtube.com');assert.equal(trial.destination.port,443);
 assert.equal(trial.destination.visibility,'unlisted');assert(trial.destination.channel_id&&trial.destination.event_id);
 assert.equal(trial.accepted_content_and_privacy_preserved,true);
 assert.equal(trial.verification_order,'studio-before-ingest-public-before-go-live');
 assert.equal(trial.go_live_requires_public_proof,true);
 assert.equal(trial.studio_preflight?.path,config.output+'/studio-preflight.json');
 assert(/^[a-f0-9]{64}$/.test(trial.studio_preflight.sha256));
 for(const [key,name]of [['state','studio-preflight-state.txt'],['screenshot','studio-preflight.png']]){
  assert.equal(trial.studio_evidence?.[key]?.path,config.output+'/'+name);assert(/^[a-f0-9]{64}$/.test(trial.studio_evidence[key].sha256));
 }
 assert.deepEqual(trial.post_ingest_verification,{intent:config.output+'/public-credit-intent.json',studio_observation:config.output+'/studio-ingest-observed.json',receipt:config.output+'/public-credit-result.json'});
 assert.equal(trial.audience_credit,'h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/');
 assert.deepEqual(trial.public_credit_readback,{url:'https://www.youtube.com/watch?v='+trial.destination.event_id,method:'GET',credentials:false,maximum_bytes:4194304});
 requireSignedCa(trial,config.sources);
 assert.equal(trial.machine_id.path,'/etc/machine-id');assert(/^[a-f0-9]{64}$/.test(trial.machine_id.sha256));
 async function bound(x){signal?.throwIfAborted();if(x&&typeof x==='object'){if(x.path&&x.sha256)assert.equal(hash(await readFile(x.path)),x.sha256,x.path);for(const v of Object.values(x))await bound(v);}}
 await bound(grant);for(const [p,h]of Object.entries(config.sources))assert.equal(hash(await readFile(p)),h,p);
 assert.equal(config.shutdown_budget,import.meta.dirname+'/live-shutdown-budget.json');
 const start=Date.parse(trial.start_not_before_utc),cutoff=Date.parse(trial.cutoff_utc),now=Date.now();
 assert(Number.isFinite(start)&&Number.isFinite(cutoff)&&start<=now&&now<cutoff);
 assert(cutoff<=Date.parse(grant.authority.expires_at)&&cutoff-start<=600000);
 requireSourceWindow(grant.resources.source_window.current_window,{cutoffUtc:trial.cutoff_utc,stopSeconds:trial.unit.stop_seconds});
 const unit=trial.unit;assert(/^ambient-room-native-live-[a-zA-Z0-9-]+\.service$/.test(unit.name));
 const credential=trial.credential;
 assert(/^[a-zA-Z0-9_-]+$/.test(credential.name));
 assert.equal(credential.destination_event_id,trial.destination.event_id);
 assert.equal(credential.path,'/run/user/1000/credentials/'+unit.name+'/'+credential.name);
 assert(credential.encrypted_blob?.path&&credential.encrypted_blob.sha256);
 assert(/^\/[a-zA-Z0-9_./-]+$/.test(credential.encrypted_blob.path)&&!credential.encrypted_blob.path.split('/').includes('..'));
 // Static settings are signed. Active/monotonic invocation facts are checked
 // independently at startup and again by the credential-bearing child.
 const p=unit.properties;
 const cpuLimit=liveCpuContract(unit);
 requireCleanLiveEnvironment(p);
 for(const [k,v]of Object.entries({ActiveState:'active',SubState:'running',CPUQuotaPerSecUSec:cpuLimit.perSecond,MemoryMax:'536870912',MemorySwapMax:'0',TasksMax:'32',KillMode:'control-group',Restart:'no',LimitCORE:'0'}))assert.equal(p[k],v,k);
 assert.deepEqual(new Set(p.RestrictAddressFamilies.split(' ')),new Set(['AF_UNIX','AF_INET','AF_INET6']));
 assert.equal(unit.stop_seconds,10);assert(Number.isSafeInteger(unit.runtime_seconds)&&unit.runtime_seconds>0&&unit.runtime_seconds+10<=600);
 let unitEnteredUs=null,unitState=null;
 if(phase==='pre-launch'){
  // The supervisor stays outside. guardedUnit creates the signed unit ONCE;
  // neither preflight nor the worker creates another unit with this name.
  const shown=await runCommand('/usr/bin/systemctl',['--user','show',unit.name,'-pLoadState','-pActiveState','-pMainPID','-pControlGroup','-pInvocationID'],{signal,timeout:5000,maxBuffer:4096});
  assert([0,4].includes(shown.status));
  requireUnusedLiveUnit(Object.fromEntries(shown.stdout.toString().trim().split('\n').map(l=>{const i=l.indexOf('=');return[l.slice(0,i),l.slice(i+1)];})));
 }else{
  const keys=new Set([...Object.keys(p),'ActiveState','SubState','MainPID','ActiveEnterTimestampMonotonic','ControlGroup','InvocationID']);
  const shown=await runCommand('/usr/bin/systemctl',['--user','show',unit.name,...[...keys].map(k=>'-p'+k)],{signal,timeout:5000,maxBuffer:4096});assert.equal(shown.status,0);
  const state=Object.fromEntries(shown.stdout.toString().trim().split('\n').map(l=>{const i=l.indexOf('=');return[l.slice(0,i),l.slice(i+1)];}));
  unitState=state;
  requireRunningLiveUnit(state,unit,{insideUnit:phase==='in-unit',invocation,cgroup:phase==='in-unit'?await readFile('/proc/self/cgroup','utf8'):null});
  unitEnteredUs=BigInt(state.ActiveEnterTimestampMonotonic);
 }
 const clock=liveDeadlines(trial,grant.authority,{unitEnteredUs});
 Object.assign(config,clock);
 return {grant,trial,config,digest,unitState,cutoffMonoMs:clock.cutoffMonoMs};
}

export function requirePublicGoLiveProof(trial,digest,proof,startup,unitState,{now=Date.now()/1000}={}){
 assert.equal(trial.go_live_requires_public_proof,true);
 assert(proof&&proof.verified===true,'Actual public proof required before Go live');
 assert.equal(proof.proposal_sha256,digest);assert.equal(startup.proposal_sha256,digest);assert.equal(startup.validated,true);
 for(const key of ['event_id','channel_id'])assert.equal(proof[key],trial.destination[key]);
 assert(Number.isSafeInteger(proof.controller_pid)&&proof.controller_pid>0);assert.equal(proof.controller_pid,startup.controller_pid);
 assert(/^[a-f0-9]{64}$/.test(proof.description_sha256??''));
 assert(Number.isFinite(proof.checked_at)&&0<=now-proof.checked_at&&now-proof.checked_at<=150,'Fresh public proof required');
 assert.equal(startup.worker.unit,trial.unit.name);assert.equal(unitState.ActiveState,'active');assert.equal(unitState.SubState,'running');
 assert(/^[a-f0-9]{32}$/.test(proof.worker_invocation??''));
 assert.equal(proof.worker_invocation,startup.worker.state.InvocationID);assert.equal(proof.worker_invocation,unitState.InvocationID);
 assert.equal(unitState.MainPID,startup.worker.state.MainPID);
}

export async function verifyPublicGoLiveProof(configPath){
 const config=JSON.parse(await readFile(configPath));assert.equal(configPath,config.output+'/worker-config.json');
 const proof=JSON.parse(await readFile(config.output+'/public-credit-result.json'));
 const selected=await verifyLiveProduction(configPath,{phase:'supervisor',invocation:proof.worker_invocation});
 const startup=JSON.parse(await readFile(config.output+'/live-startup.json'));
 requirePublicGoLiveProof(selected.trial,selected.digest,proof,startup,selected.unitState);
 return {verified:true,event_id:selected.trial.destination.event_id,channel_id:selected.trial.destination.channel_id,worker_invocation:proof.worker_invocation};
}

// Read-only gate immediately before the operator's separately confirmed browser
// action. This never starts a sender or activates a YouTube event.
if(process.argv[1]===import.meta.filename){
 try{console.log(JSON.stringify(await verifyPublicGoLiveProof(process.argv[2])));}
 catch{console.error('Public proof not valid for Go live');process.exitCode=1;}
}
