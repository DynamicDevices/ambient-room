// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {readFile,readlink,realpath,writeFile} from 'node:fs/promises';
import {createWriteStream} from 'node:fs';
import {spawn,spawnSync} from 'node:child_process';
import {once} from 'node:events';
import {createHash,randomBytes} from 'node:crypto';
import {hostname,userInfo} from 'node:os';
import {verifyLiveProduction} from './live-production-authority.mjs';
import {WorkerWireBudget} from './worker-wire-budget.mjs';
import {developmentProposal,developmentDigest,executionSubject,authorityVerifier,requireRuntimeSelection} from './runtime-selection.mjs';
export const proposal=developmentProposal;
export const digest=developmentDigest;
export const sha=x=>createHash('sha256').update(x).digest('hex');
export async function verify(){
 requireRuntimeSelection();
 const before=await readFile(proposal),v=spawnSync(authorityVerifier,['--verify',proposal],{encoding:'utf8',timeout:20000,maxBuffer:4096});assert.equal(v.status,0);assert(v.stdout.includes('VERIFIED_PROPOSAL_SHA256='+digest));assert((await readFile(proposal)).equals(before));
 const grant=JSON.parse(before),actor=grant.resources.live_trial_workflow.actor;assert.equal(grant.proposal_sha256,digest);
 assert.deepEqual(actor,{host:hostname(),user:userInfo().username,uid:process.getuid(),subject:executionSubject});
 assert.equal(grant.authority.subject,executionSubject);assert(Date.now()+780000<Date.parse(grant.authority.expires_at));
 async function bound(x){if(x&&typeof x==='object'){if(x.path&&x.sha256)assert.equal(sha(await readFile(x.path)),x.sha256,x.path);for(const v of Object.values(x))await bound(v);}}await bound(grant);return grant;
}
function show(unit,names){const x=spawnSync('/usr/bin/systemctl',['--user','show',unit,...names.map(x=>'-p'+x)],{encoding:'utf8',timeout:5000,maxBuffer:65536});assert.equal(x.status,0);return Object.fromEntries(x.stdout.trim().split('\n').map(s=>{const i=s.indexOf('=');return [s.slice(0,i),s.slice(i+1)];}));}
export async function processProof(pid,tool,expectedHash){
 const text=await readFile('/proc/'+pid+'/status','utf8'),fields=Object.fromEntries(text.split('\n').filter(l=>/^(Uid|PPid|NoNewPrivs|Seccomp|Seccomp_filters|CapEff|CapPrm|CapInh|CapAmb|CapBnd):/.test(l)).map(l=>{const i=l.indexOf(':');return [l.slice(0,i),l.slice(i+1).trim()];}));
 const exe=await readlink('/proc/'+pid+'/exe');assert.equal(exe,await realpath(tool));assert.equal(sha(await readFile('/proc/'+pid+'/exe')),expectedHash);
 assert(fields.Uid.split(/\s+/).every(v=>v===String(process.getuid())));assert.equal(fields.NoNewPrivs,'1');assert.equal(fields.Seccomp,'2');assert(+fields.Seccomp_filters>=1);for(const key of ['CapEff','CapPrm','CapInh','CapAmb'])assert(/^0+$/.test(fields[key]),key);
 assert.equal(await readlink('/proc/'+pid+'/ns/user'),await readlink('/proc/self/ns/user'));return {pid,exe,fields};
}
export async function guardedUnit({out,name,tool,args,seconds=170,wholeDeadlineMonoMs=null,generatedBuild=null,sharedWorker=false,feed=async child=>child.stdin.end(),outputPath=null,encodedVideo=false}){
 let production=null,sharedFrames=0;
 if(sharedWorker){
  assert.equal(args[2],out+'/worker-config.json');
  const config=JSON.parse(await readFile(args[2]));
  sharedFrames=config.mode==='diagnostic'?320:12000;
  if(config.live_production){
   production=await verifyLiveProduction(args[2]);
   seconds=production.trial.unit.runtime_seconds;
   wholeDeadlineMonoMs=Math.min(wholeDeadlineMonoMs??Infinity,production.cutoffMonoMs);
  }
 }
 // Select the COMPLETE production grant, not development plus an inferred
 // exception. Without that signature this remains the AF_UNIX-only DEV path.
 const grant=production?.grant??await verify();
 if(wholeDeadlineMonoMs!==null){assert(Number.isSafeInteger(seconds)&&seconds>0&&seconds<=770);assert(Number.isFinite(wholeDeadlineMonoMs)&&(seconds+10)*1000<=wholeDeadlineMonoMs-Number(process.hrtime.bigint()/1000n)/1000,'Phase cannot reset or exceed local whole deadline');}
 else assert([170,770].includes(seconds));
 let toolHash=grant.resources.native_renderer.tool_bindings.find(x=>x.path===tool)?.sha256??grant.resources.native_encoder.tool_bindings.find(x=>x.path===tool)?.sha256;
 if(!toolHash&&tool===grant.resources.local_media_placement?.installed_pyav.python.path)toolHash=grant.resources.local_media_placement.installed_pyav.python.sha256;
 if(!toolHash){assert(generatedBuild&&generatedBuild.complete&&generatedBuild.tool==='/usr/bin/c++'&&tool===out+'/geometry-diagnostic');assert.equal(generatedBuild.candidate_sha256,sha(await readFile(tool)));toolHash=generatedBuild.candidate_sha256;}
 assert.equal(sha(await readFile(tool)),toolHash);
 if(sharedWorker){
  assert.equal(tool,process.execPath);
  assert.deepEqual(args,['--max-old-space-size=256',import.meta.dirname+'/native-scene-worker.mjs',out+'/worker-config.json']);
  const config=JSON.parse(await readFile(args[2]));assert.equal(config.output,out);assert(['diagnostic','ten-minute-qualification'].includes(config.mode));
  assert.equal(Boolean(config.live_production),Boolean(production),'Exact production grant/unit required for live sender');
  assert.equal(config.sources[args[1]],sha(await readFile(args[1])));assert(config.build.complete&&config.build.cleanup_accepted&&config.build.tool==='/usr/bin/c++');
  assert.equal(config.build.candidate_sha256,sha(await readFile(config.binary)));
  for(const [path,hash]of Object.entries(config.sources))assert.equal(sha(await readFile(path)),hash,path);
 }
 if(encodedVideo)assert((sharedWorker||generatedBuild&&['--scene-encode-probe','--scene-headroom','--scene-perspective-preview','--scene-state-probe','--scene-state-headroom','--scene-live-diagnostic','--scene-live-qualification'].includes(args[0]))&&outputPath,'Only explicit owned encoded scene modes get the signed cumulative video bound');
 const rawOutputBound=encodedVideo?grant.resources.native_renderer.media.cumulative_encoded_video_bytes_max:16777216;
 const wireBudget=sharedWorker?new WorkerWireBudget(sharedFrames,rawOutputBound):null;
 const outputBound=wireBudget?.maximumWireBytes??rawOutputBound;
 const unit=production?.trial.unit.name??'ambient-room-native-encode-20261218-'+name+'-'+randomBytes(5).toString('hex')+'.service';
 const families=production?'AF_UNIX AF_INET AF_INET6':'AF_UNIX';
 const props=['NoNewPrivileges=yes','SystemCallFilter=@system-service','RestrictAddressFamilies='+families,'UMask=0077','CPUQuota=100%','MemoryMax=512M','MemorySwapMax=0','TasksMax=32','KillMode=control-group','RuntimeMaxSec='+seconds,'TimeoutStopSec=10','Restart=no'];
 if(production)props.push('LimitCORE=0','LoadCredentialEncrypted='+production.trial.credential.name+':'+production.trial.credential.encrypted_blob.path);
 const argv=['--user','--pipe','--wait','--collect','--quiet','--service-type=exec','--unit='+unit,...props.map(p=>'--property='+p),'/usr/bin/setpriv','--no-new-privs','--inh-caps=-all','--ambient-caps=-all','--','/usr/bin/dash','-c','printf "NATIVE_GATE_READY\\n" >&2; IFS= read -r gate; [ "$gate" = "CONTINUE" ] || exit 90; exec "$@"','native-scene-gate',tool,...args];
 const receipt={name,unit,tool,tool_sha256:toolHash,args,argv,complete:false,started_at:new Date().toISOString()};
 if(production){
  receipt.proposal_sha256=production.digest;
  await writeFile(production.trial.launch_receipt,JSON.stringify({proposal_sha256:production.digest,unit,controller_pid:process.pid,started_at:receipt.started_at})+'\n',{flag:'wx',mode:0o600});
 }
 await writeFile(out+'/'+name+'-started.json',JSON.stringify(receipt)+'\n',{flag:'wx',mode:0o600});
 const child=spawn('/usr/bin/systemd-run',argv,{stdio:['pipe','pipe','pipe']}),closed=once(child,'close');closed.catch(()=>{});
 const sink=outputPath?createWriteStream(outputPath,{flags:'wx',mode:0o600}):null;
 let total=0,errorBytes=0,stderr='',failed=null,gateResolve,gateReject,portResolve,portReject;
 const ready=new Promise((a,b)=>{gateResolve=a;gateReject=b;}),portReady=new Promise((a,b)=>{portResolve=a;portReject=b;});ready.catch(()=>{});portReady.catch(()=>{});
 const fail=error=>{failed??=error;gateReject(error);portReject(error);child.stdin.destroy();child.kill('SIGTERM');};
 child.once('error',fail);child.stdin.on('error',fail);sink?.on('error',fail);
 child.stdout.on('data',bytes=>{try{total+=bytes.length;if(total>outputBound)return fail(Error('Native output bound'));wireBudget?.push(bytes);if(sink&&!sink.write(bytes)){child.stdout.pause();sink.once('drain',()=>child.stdout.resume());}}catch(error){fail(error);}});
 child.stderr.on('data',bytes=>{errorBytes+=bytes.length;if(errorBytes>1048576)return fail(Error('Native stderr bound'));stderr+=bytes.toString('utf8');if(stderr.includes('NATIVE_GATE_READY\n'))gateResolve();if(stderr.includes('PORT_SCENE_GATE_READY\n'))portResolve();});
 closed.then(()=>{gateReject(Error('Native gate exited'));portReject(Error('Native program exited before internal gate'));},fail);
 const timer=setTimeout(()=>fail(Error('Native whole-job deadline')),seconds*1000+10000);
 try{
  await ready;
  const state=show(unit,['ActiveState','SubState','MainPID','InvocationID','ControlGroup','CPUQuotaPerSecUSec','MemoryMax','MemorySwapMax','TasksMax','RestrictAddressFamilies','RuntimeMaxUSec','TimeoutStopUSec','KillMode','UMask']);receipt.state=state;receipt.pid=+state.MainPID;
  assert.equal(state.ActiveState,'active');assert.equal(state.SubState,'running');assert(/^[a-f0-9]{32}$/.test(state.InvocationID));
  const runtime=[Math.floor(seconds/60)?Math.floor(seconds/60)+'min':null,seconds%60?(seconds%60)+'s':null].filter(Boolean).join(' ');
  for(const [key,value]of Object.entries({CPUQuotaPerSecUSec:'1s',MemoryMax:'536870912',MemorySwapMax:'0',TasksMax:'32',RestrictAddressFamilies:families,RuntimeMaxUSec:runtime,TimeoutStopUSec:'10s',KillMode:'control-group',UMask:'0077'}))assert.equal(state[key],value,key);
  const dashHash=grant.resources.native_encoder.tool_bindings.find(x=>x.path==='/usr/bin/dash').sha256;receipt.wrapper=await processProof(receipt.pid,'/usr/bin/dash',dashHash);
  const parentArgs=(await readFile('/proc/'+receipt.wrapper.fields.PPid+'/cmdline','utf8')).split('\0');assert(parentArgs[0].endsWith('/systemd')&&parentArgs.includes('--user'));
  assert(state.ControlGroup.endsWith('/'+unit));assert((await readFile('/proc/'+receipt.pid+'/cgroup','utf8')).includes(state.ControlGroup));
  const cg='/sys/fs/cgroup'+state.ControlGroup;
  for(const [key,value]of [['memory.max','536870912'],['memory.swap.max','0'],['pids.max','32']])assert.equal((await readFile(cg+'/'+key,'utf8')).trim(),value);
  const cpu=(await readFile(cg+'/cpu.max','utf8')).trim().split(/\s+/).map(Number);assert.equal(cpu[0],cpu[1]);
  child.stdin.write('CONTINUE\n');
  if(generatedBuild||sharedWorker)await portReady;else await new Promise(resolve=>setTimeout(resolve,75));
  receipt.executable=await processProof(receipt.pid,tool,toolHash);
  await writeFile(out+'/'+name+'-admission.json',JSON.stringify(receipt)+'\n',{flag:'wx',mode:0o600});
  let acceptedCompletion=false;
  const feeding=feed(child,receipt,()=>{assert(sharedWorker,'Only the typed shared worker has a final completion message');acceptedCompletion=true;});
  await Promise.race([feeding,closed.then(()=>{if(!acceptedCompletion)throw Error('Native exited during input');return feeding;})]);
  const [code]=await closed;if(failed)throw failed;assert.equal(code,0,'Native '+name+' exit');
  wireBudget?.finish();
  if(sink){sink.end();await once(sink,'finish');}
  receipt.complete=true;
 }catch(error){receipt.error=String(error.message).slice(0,2000);throw error;}
 finally{
  clearTimeout(timer);receipt.stderr=stderr;receipt.output_bytes=total;if(wireBudget)receipt.encoded_payload_bytes=wireBudget.rawBytes;
  if(receipt.state?.ControlGroup){const cg='/sys/fs/cgroup'+receipt.state.ControlGroup;receipt.resources={};for(const key of ['memory.peak','memory.swap.current','cpu.stat']){try{receipt.resources[key]=(await readFile(cg+'/'+key,'utf8')).trim();}catch{receipt.resources[key]='unavailable after exit';}}}
  if(!receipt.complete){spawnSync('/usr/bin/systemctl',['--user','stop',unit],{encoding:'utf8',timeout:11000,maxBuffer:4096});if(child.exitCode===null&&child.signalCode===null)child.kill('SIGTERM');}
  if(sink&&!sink.writableFinished)sink.destroy();
  receipt.cleanup=show(unit,['ActiveState','MainPID','ControlGroup']);receipt.cleanup_accepted=['inactive','failed'].includes(receipt.cleanup.ActiveState)&&receipt.cleanup.MainPID==='0'&&receipt.cleanup.ControlGroup==='';
  receipt.finished_at=new Date().toISOString();await writeFile(out+'/'+name+'-result.json',JSON.stringify(receipt,null,2)+'\n',{flag:'wx',mode:0o600});assert(receipt.cleanup_accepted,'Native owned cleanup');
 }
 return receipt;
}
