// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Original CT105 observer only, on its existing authenticated SSH/FIFO route.
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {randomBytes} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
import {verify,sha} from './guarded-unit.mjs';
import {sampleNativeClock} from './native-clock-sample.mjs';
import {NativeSourceFeed} from './native-source-feed.mjs';
import {PacketDecoder,encodePacket,clockBounds,remoteNowBounds} from '../../scripts/browser-room-transport.mjs';
import {FourReplyInbox} from './four-reply-inbox-20261218.mjs';
import {ownedSourceStopCode,closeSourceTransport} from './source-cleanup.mjs';
import {abortable,onAbort,writeBytes,runCommand,terminateChild,deadlineSignal} from './finite-io.mjs';
import {SOURCE_VERIFY_MS,SOURCE_STOP_MS,SOURCE_FAILURE_READ_MS,SOURCE_FINISH_MS} from './live-shutdown-budget.mjs';
import {knownHostName} from './ssh-known-host.mjs';
import {requireSourceWindow} from './source-window.mjs';
export const quote=s=>"'"+s.replaceAll("'","'\\''")+"'";
export const nonMultiplexedSshArgs=args=>['-o','ControlMaster=no','-o','ControlPath=none',...args];
// Repeated state JSON is losslessly compressed by the existing authenticated
// SSH connection. No new endpoint, credential, trust or source-time change.
const sourceSsh=grant=>nonMultiplexedSshArgs(['-T','-C','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ForwardAgent=no','-o','HostKeyAlias='+grant.resources.proxmox.address,grant.resources.proxmox.alias]);
const run=async(tool,args,options={})=>{const r=await runCommand(tool,tool==='ssh'?nonMultiplexedSshArgs(args):args,options);assert.equal(r.status,0,tool+' failed');return r.stdout;};
export async function verifySourceWindow(grant,{signal,cutoffUtc=null,stopSeconds=10}={}){
 requireSourceWindow(grant.resources.source_window.current_window,{cutoffUtc,stopSeconds});
 const path=grant.resources.local_media_placement.consumed_source_activation.path;
 const raw=await readFile(path);assert.equal(sha(raw),grant.resources.local_media_placement.consumed_source_activation.sha256);
 const window=grant.resources.source_window.current_window,ha=grant.resources.source_window.ha;
 const receipt=JSON.parse(raw);assert(receipt.complete&&receipt.restore_guard===window.expiry_guard&&receipt.restores_by===window.expires_at);
 const route=Object.fromEntries((await run('ssh',['-G','-p',String(ha.port),ha.user+'@'+ha.address],{signal})).toString().split('\n').filter(Boolean).map(line=>{const at=line.indexOf(' ');return [line.slice(0,at),line.slice(at+1)];}));
 assert.equal(route.hostname,ha.address);assert.equal(route.user,ha.user);assert.equal(Number(route.port),Number(ha.port));
 const haKnown=(await run('ssh-keygen',['-F',knownHostName(ha.address,Number(route.port))],{signal})).toString().split('\n').filter(l=>!l.startsWith('#')&&l.split(/\s+/)[1]==='ssh-ed25519').join('\n')+'\n';
 assert((await run('ssh-keygen',['-lf','-','-E','sha256'],{input:haKnown,signal})).toString().includes(ha.ed25519));
 const guardCode="import hashlib,json,sys\nif sys.flags.optimize:\n raise RuntimeError('Python optimisation is forbidden for source guard checks')\nfrom pathlib import Path;p=Path("+JSON.stringify(window.stage)+");r=json.loads((p/'guard-ready.json').read_bytes());assert r['deadline']=="+JSON.stringify(window.expires_at)+";assert r['script_sha256']=="+JSON.stringify(receipt.independent_expiry.script_sha256)+";assert hashlib.sha256((p/'restore.py').read_bytes()).hexdigest()==r['script_sha256'];assert r['pid']=="+Number(receipt.independent_expiry.pid)+";assert Path('/proc/'+str(r['pid'])+'/cmdline').read_bytes().split(b'\\0')[:2]==[b'python3',str(p/'restore.py').encode()];print('exact_source_guard_verified')";
 assert((await run('ssh',['-p',String(ha.port),'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ForwardAgent=no','-o','ConnectTimeout=10',ha.user+'@'+ha.address,'systemctl is-active '+quote(window.expiry_guard+'.service')+' && docker exec homeassistant python3 -I -S -E -B -c '+quote(guardCode)],{signal})).toString().includes('exact_source_guard_verified'));
 requireSourceWindow(window,{cutoffUtc,stopSeconds});
 return {receipt_sha256:sha(raw),guard_verified:true,activation_replayed:false};
}
export async function sourceConnection(out,{signal,cleanupSignal}={}){
 const grant=await verify({signal,minimumRemainingMs:920000}),sshBase=sourceSsh(grant),ct=String(grant.resources.proxmox.ct);assert(/^\d+$/.test(ct));
 const request=JSON.parse(await readFile(out+'/stage-request.private.json'));
 const fallbackStage='/var/lib/ambient-room/diagnostics/browser-ten-minute-20261218-'+randomBytes(8).toString('hex');
 const expected=request.registration??{stage:fallbackStage,unit:'ambient-'+fallbackStage.split('/').at(-1)+'.service'};
 const config=JSON.parse(await readFile(out+'/worker-config.json'));if(config.live_production)assert(request.registration,'Production stage must be frozen before signing');
 ownedSourceStopCode(expected);
 // Persist exact identity before starting anything; malformed/lost replies must
 // not turn a known owned launch into an unaddressable remote observer.
 await writeFile(out+'/source-launch-intent.json',JSON.stringify(expected)+'\n',{flag:'wx',mode:0o600});
 let remote={...expected,startup:{}};
 const stop=async()=>{
  // Bounded20s SSH stop, after fresh verification; no new workload is launched.
  const deadline=deadlineSignal(Number(process.hrtime.bigint()/1000n)/1000+SOURCE_VERIFY_MS);
  try{await verify({signal:cleanupSignal?AbortSignal.any([cleanupSignal,deadline.signal]):deadline.signal,minimumRemainingMs:SOURCE_VERIFY_MS+SOURCE_STOP_MS});}
  finally{deadline.close();}
  const code=ownedSourceStopCode(remote);
  return (await run('ssh',[...sshBase,'pct exec '+ct+' -- python3 -I -S -E -B -c '+quote(code)],{signal:cleanupSignal,timeout:SOURCE_STOP_MS})).toString();
 };
 try{
  const staged=await runCommand('/usr/bin/python3',['-I','-S','-E','-B',import.meta.dirname+'/stage-native-scene-peer.py',out+'/stage-request.private.json',expected.stage,...(config.live_production?[out+'/worker-config.json',process.execPath]:[])],{signal,timeout:60000,maxBuffer:65536});
  const reply=staged.stdout?.length?JSON.parse(staged.stdout):null;
  assert(reply&&reply.stage===expected.stage&&reply.unit===expected.unit,'Source response identity changed');
  remote=reply;ownedSourceStopCode(remote);
  await writeFile(out+'/staging.stderr',staged.stderr??Buffer.alloc(0),{flag:'wx',mode:0o600});
  await writeFile(out+'/source-registration.json',JSON.stringify(remote,null,2)+'\n',{flag:'wx',mode:0o600});
  assert(staged.status===0&&remote.launch_exit_code===0,'Source-only launch failed');
  assert(remote.startup?.MainPID&&/^[a-f0-9]{32}$/.test(remote.startup.InvocationID));
  signal?.throwIfAborted();
 }catch(error){
  // Reconcile even if startup metadata or registration persistence failed.
  const cleanup=JSON.parse(await stop());await writeFile(out+'/source-cleanup.json',JSON.stringify(cleanup,null,2)+'\n',{flag:'wx',mode:0o600});throw error;
 }
 const paired='pct exec '+ct+' -- runuser -u ambient -- timeout 900 /bin/sh -c '+quote('exec 3<&0; cat <&3 > '+quote(remote.stage+'/in.fifo')+' & inbound=$!; exec 3<&-; cat '+quote(remote.stage+'/out.fifo')+'; kill "$inbound" 2>/dev/null || true; wait "$inbound" 2>/dev/null || true');
 const pipe=spawn('ssh',[...sshBase,paired],{stdio:['pipe','pipe','pipe']}),closed=once(pipe,'close'),inbox=new FourReplyInbox(new PacketDecoder());
 let stderr='',complete=false,consuming,feed,stopping=false;
 const fail=e=>inbox.fail(e);
 const off=onAbort(signal,error=>{fail(error);pipe.stdin.destroy();void terminateChild(pipe);});
 closed.catch(fail);pipe.stdout.on('data',x=>inbox.push(x));pipe.stderr.on('data',x=>{stderr=(stderr+x.toString()).slice(-8192);});
 pipe.stdin.on('error',fail);pipe.once('error',fail);pipe.once('close',code=>{if(!complete||code!==0)fail(Error('Original source transport closed: '+stderr.slice(-1000)));});
 const write=header=>writeBytes(pipe.stdin,encodePacket(header),signal);
 const exchange=async h=>{const next=abortable(inbox.next(),signal);next.catch(()=>{});await write(h);return next;};
 const read=async(name,readSignal=signal)=>{
  assert(['result.json','source.json'].includes(name));
  return run('ssh',[...sshBase,'pct exec '+ct+' -- cat '+quote(remote.stage+'/results/'+name)],{signal:readSignal,timeout:SOURCE_FAILURE_READ_MS,maxBuffer:65536});
 };
 try{
  const ready=await exchange({schema:1,kind:'start'});assert.equal(ready.header.kind,'source_ready');assert.equal(ready.payload.length,0);
  assert(ready.header.fresh_channels===17&&ready.header.optional_colour_absent===true&&ready.header.reconnected===true);
  assert.equal(ready.header.pid,Number(remote.startup.MainPID));assert.equal(ready.header.invocation,remote.startup.InvocationID);
  const sent=sampleNativeClock(),nonce=randomBytes(16).toString('hex'),reply=await exchange({schema:1,kind:'clock',nonce}),received=sampleNativeClock();
  assert(reply.header.kind==='clock'&&reply.header.nonce===nonce&&reply.payload.length===0);
  const clock=clockBounds({sentWallMs:sent.wallMs,sentMonoMs:sent.monoMs,receivedMonoMs:received.monoMs,receivedWallMs:received.wallMs,remoteWallMs:reply.header.wall_ms});
  feed=new NativeSourceFeed(()=>remoteNowBounds(clock,sampleNativeClock()));
  let firstResolve,firstReject,finishResolve,finishReject;
  const first=new Promise((a,b)=>{firstResolve=a;firstReject=b;}),finished=new Promise((a,b)=>{finishResolve=a;finishReject=b;});
  first.catch(()=>{});finished.catch(()=>{});
  await write({schema:1,kind:'watch'});
  consuming=(async()=>{try{while(true){
   const sentAt=process.hrtime.bigint(),packet=await exchange({schema:1,kind:stopping?'finish':'state'});
   if(packet.header.kind==='source_complete'){assert(stopping);assert.equal(packet.payload.length,0);assert(packet.header.result.complete&&packet.header.result.network_thread_stopped);complete=true;finishResolve(packet.header.result);return;}
   feed.accept(packet);firstResolve();
   const elapsed=Number(process.hrtime.bigint()-sentAt)/1000000;
   if(!stopping)await delay(Math.max(0,250-elapsed),undefined,{signal});
  }}catch(e){feed.failed??=e;firstReject(e);finishReject(e);}})();
  await abortable(first,signal);
  return {remote,ready:ready.header,clock,feed,
   async finish(){stopping=true;const ending=deadlineSignal(Number(process.hrtime.bigint()/1000n)/1000+SOURCE_FINISH_MS);
    let receipt;
    try{const finalSignal=AbortSignal.any([signal,ending.signal]);receipt=await abortable(finished,finalSignal);pipe.stdin.end();const[code]=await abortable(closed,finalSignal);assert.equal(code,0);await abortable(consuming,finalSignal);inbox.end();}
    finally{ending.close();}
    // Two20s bounded reads, not another780s workload reservation.
    const verification=deadlineSignal(Number(process.hrtime.bigint()/1000n)/1000+SOURCE_VERIFY_MS);
    try{await verify({signal:AbortSignal.any([signal,verification.signal]),minimumRemainingMs:SOURCE_VERIFY_MS+2*SOURCE_FAILURE_READ_MS});}finally{verification.close();}
    const raw=await read('result.json');const saved=JSON.parse(raw);assert.deepEqual(saved,receipt);
    await writeFile(out+'/source-result.json',raw,{flag:'wx',mode:0o600});await writeFile(out+'/source-startup.private.json',await read('source.json'),{flag:'wx',mode:0o600});
    return saved;
   },
   async close(){off();if(!complete)fail(Error('Source closing'));await closeSourceTransport(pipe);const cleanup=JSON.parse(await stop());await writeFile(out+'/source-cleanup.json',JSON.stringify(cleanup,null,2)+'\n',{flag:'wx',mode:0o600});if(!complete)try{await writeFile(out+'/source-failure.json',await read('result.json',cleanupSignal),{flag:'wx',mode:0o600});}catch{}await writeFile(out+'/source-transport.stderr',stderr,{flag:'wx',mode:0o600});}
  };
 }catch(e){off();fail(e);await closeSourceTransport(pipe);const cleanup=JSON.parse(await stop());await writeFile(out+'/source-cleanup.json',JSON.stringify(cleanup,null,2)+'\n',{flag:'wx',mode:0o600});throw e;}
}
