// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Original CT105 observer only, on its existing authenticated SSH/FIFO route.
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {spawn,spawnSync} from 'node:child_process';
import {once} from 'node:events';
import {randomBytes} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
import {verify,sha} from './guarded-unit.mjs';
import {sampleNativeClock} from './native-clock-sample.mjs';
import {NativeSourceFeed} from './native-source-feed.mjs';
import {PacketDecoder,encodePacket,clockBounds,remoteNowBounds} from '../../scripts/browser-room-transport.mjs';
import {FourReplyInbox} from './four-reply-inbox-20261218.mjs';
export const quote=s=>"'"+s.replaceAll("'","'\\''")+"'";
// Repeated state JSON is losslessly compressed by the existing authenticated
// SSH connection. No new endpoint, credential, trust or source-time change.
export const sshBase=['-T','-C','-o','ControlMaster=no','-o','ControlPath=none','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ForwardAgent=no','-o','HostKeyAlias=192.168.68.52','proxmox-host'];
const run=(tool,args,{input,timeout=20000,maxBuffer=65536}={})=>{const r=spawnSync(tool,args,{input,timeout,maxBuffer});assert.equal(r.status,0,tool+' failed: '+r.stderr?.toString().slice(0,800));return r.stdout;};
export async function verifySourceWindow(grant){
 const path=grant.resources.local_media_placement.consumed_source_activation.path;
 const raw=await readFile(path);assert.equal(sha(raw),grant.resources.local_media_placement.consumed_source_activation.sha256);
 const receipt=JSON.parse(raw);assert(receipt.complete&&receipt.restore_guard==='ambient-room-native-source-expiry-20261219'&&receipt.restores_by==='2026-12-22T14:00:00Z');
 const haKnown=run('ssh-keygen',['-F','[192.168.68.135]:22222']).toString().split('\n').filter(l=>!l.startsWith('#')&&l.split(/\s+/)[1]==='ssh-ed25519').join('\n')+'\n';
 assert(run('ssh-keygen',['-lf','-','-E','sha256'],{input:haKnown}).toString().includes('SHA256:bpqqaDEtc80vUnL2tLhGZDbyZZoUa46G5QTR1KzQsrQ'));
 const guardCode="import hashlib,json;from pathlib import Path;p=Path('/share/ambient-lamp-bridge-20261209/native-source-window-20261219');r=json.loads((p/'guard-ready.json').read_bytes());assert r['deadline']=='2026-12-22T14:00:00Z';assert r['script_sha256']=="+JSON.stringify(receipt.independent_expiry.script_sha256)+";assert hashlib.sha256((p/'restore.py').read_bytes()).hexdigest()==r['script_sha256'];assert r['pid']=="+Number(receipt.independent_expiry.pid)+";assert Path('/proc/'+str(r['pid'])+'/cmdline').read_bytes().split(b'\\0')[:2]==[b'python3',str(p/'restore.py').encode()];print('exact_source_guard_verified')";
 assert(run('ssh',['-p','22222','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ForwardAgent=no','-o','ConnectTimeout=10','root@192.168.68.135','systemctl is-active ambient-room-native-source-expiry-20261219.service && docker exec homeassistant python3 -c '+quote(guardCode)]).toString().includes('exact_source_guard_verified'));
 return {receipt_sha256:sha(raw),guard_verified:true,activation_replayed:false};
}
export async function sourceConnection(out){
 await verify();
 const staged=spawnSync('/usr/bin/python3',['-B',import.meta.dirname+'/stage-native-scene-peer.py',out+'/stage-request.private.json'],{timeout:60000,maxBuffer:65536});
 await writeFile(out+'/staging.stderr',staged.stderr??Buffer.alloc(0),{flag:'wx',mode:0o600});
 const remote=staged.stdout?.length?JSON.parse(staged.stdout):null;
 if(remote)await writeFile(out+'/source-registration.json',JSON.stringify(remote,null,2)+'\n',{flag:'wx',mode:0o600});
 assert(remote&&/^\/var\/lib\/ambient-room\/diagnostics\/browser-ten-minute-20261218-[a-z0-9_]+$/.test(remote.stage));
 assert.equal(remote.unit,'ambient-'+remote.stage.split('/').at(-1)+'.service');
 const stop=async()=>{
  await verify();
  const code="import json,pathlib,subprocess;u="+JSON.stringify(remote.unit)+";s=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',u,'-pActiveState','-pMainPID','-pInvocationID','-pExecStart'],text=True).splitlines());\nif s['ActiveState'] in ['active','activating']:\n assert "+JSON.stringify(remote.stage+'/browser-room-peer.py')+" in s['ExecStart'];assert s['InvocationID']=="+JSON.stringify(remote.startup?.InvocationID??'')+";subprocess.run(['systemctl','stop',u],check=True)\ns=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',u,'-pActiveState','-pMainPID','-pControlGroup'],text=True).splitlines());assert s['ActiveState'] in ['inactive','failed'] and s['MainPID']=='0';g=s['ControlGroup'];p=pathlib.Path('/sys/fs/cgroup')/g.lstrip('/')/'cgroup.procs';assert not g or not p.exists() or not p.read_text().strip();print(json.dumps(s))";
  return run('ssh',[...sshBase,'pct exec 105 -- python3 -c '+quote(code)],{timeout:20000}).toString();
 };
 if(staged.status!==0||remote.launch_exit_code!==0){await stop();throw Error('Source-only launch failed: '+remote.startup_error);}
 const paired='pct exec 105 -- runuser -u ambient -- timeout 900 /bin/sh -c '+quote('exec 3<&0; cat <&3 > '+quote(remote.stage+'/in.fifo')+' & inbound=$!; exec 3<&-; cat '+quote(remote.stage+'/out.fifo')+'; kill "$inbound" 2>/dev/null || true; wait "$inbound" 2>/dev/null || true');
 const pipe=spawn('ssh',[...sshBase,paired],{stdio:['pipe','pipe','pipe']}),closed=once(pipe,'close'),inbox=new FourReplyInbox(new PacketDecoder());
 let stderr='',complete=false,consuming,feed,stopping=false;
 const fail=e=>inbox.fail(e);
 closed.catch(fail);pipe.stdout.on('data',x=>inbox.push(x));pipe.stderr.on('data',x=>{stderr=(stderr+x.toString()).slice(-8192);});
 pipe.stdin.on('error',fail);pipe.once('error',fail);pipe.once('close',code=>{if(!complete||code!==0)fail(Error('Original source transport closed: '+stderr.slice(-1000)));});
 const write=async header=>{if(!pipe.stdin.write(encodePacket(header)))await once(pipe.stdin,'drain');};
 const exchange=async h=>{const next=inbox.next();await write(h);return next;};
 const read=async(name)=>{
  assert(['result.json','source.json'].includes(name));
  return run('ssh',[...sshBase,'pct exec 105 -- cat '+quote(remote.stage+'/results/'+name)],{timeout:20000,maxBuffer:65536});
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
   if(!stopping)await delay(Math.max(0,250-elapsed));
  }}catch(e){feed.failed??=e;firstReject(e);finishReject(e);}})();
  await first;
  return {remote,ready:ready.header,clock,feed,
   async finish(){stopping=true;const receipt=await finished;pipe.stdin.end();const[code]=await closed;assert.equal(code,0);await consuming;inbox.end();
    await verify();const raw=await read('result.json');const saved=JSON.parse(raw);assert.deepEqual(saved,receipt);
    await writeFile(out+'/source-result.json',raw,{flag:'wx',mode:0o600});await writeFile(out+'/source-startup.private.json',await read('source.json'),{flag:'wx',mode:0o600});
    const cleanup=JSON.parse(run('ssh',[...sshBase,'pct exec 105 -- python3 -c '+quote("import json,pathlib,subprocess;s=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',"+JSON.stringify(remote.unit)+",'-pActiveState','-pMainPID','-pControlGroup'],text=True).splitlines());assert s['ActiveState'] in ['inactive','failed'] and s['MainPID']=='0';g=pathlib.Path('/sys/fs/cgroup')/s['ControlGroup'].lstrip('/');assert not s['ControlGroup'] or not (g/'cgroup.procs').exists() or not (g/'cgroup.procs').read_text().strip();print(json.dumps(s))")],{timeout:20000}).toString());
    await writeFile(out+'/source-cleanup.json',JSON.stringify(cleanup,null,2)+'\n',{flag:'wx',mode:0o600});return saved;
   },
   async close(){if(!complete){pipe.stdin.destroy();pipe.kill('SIGTERM');const cleanup=JSON.parse(await stop());await writeFile(out+'/source-cleanup.json',JSON.stringify(cleanup,null,2)+'\n',{flag:'wx',mode:0o600});try{await writeFile(out+'/source-failure.json',await read('result.json'),{flag:'wx',mode:0o600});}catch{}}await writeFile(out+'/source-transport.stderr',stderr,{flag:'wx',mode:0o600});}
  };
 }catch(e){pipe.stdin.destroy();pipe.kill('SIGTERM');await stop();throw e;}
}
