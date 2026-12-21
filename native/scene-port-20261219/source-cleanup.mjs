// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {terminateChild} from './finite-io.mjs';
export async function closeSourceTransport(child){
 // A valid source_complete packet does not prove that the local SSH process
 // exited. Always close/reap it; terminateChild is a no-op after actual exit.
 child.stdin.destroy();await terminateChild(child);
}
export function ownedSourceStopCode(remote){
 assert(remote&&/^\/var\/lib\/ambient-room\/diagnostics\/browser-ten-minute-20261218-[a-z0-9_]+$/.test(remote.stage));
 assert.equal(remote.unit,'ambient-'+remote.stage.split('/').at(-1)+'.service');
 // A missing startup receipt cannot veto cleanup of the unique owned stage.
 // Independently bind the configured executable, then capture the real current
 // invocation; a known different invocation remains a refusal.
 return `import fcntl,json,os,pathlib,stat,subprocess,sys
if sys.flags.optimize:
 raise RuntimeError('Python optimisation is forbidden for owned cleanup')
u=${JSON.stringify(remote.unit)}
stage=pathlib.Path(${JSON.stringify(remote.stage)})
# Claim even an as-yet absent reserved stage. A delayed bootstrap then fails
# its exclusive mkdir; an existing bootstrap shares the launch/cancel lock.
stage.mkdir(mode=0o711,exist_ok=True)
info=stage.lstat();assert stat.S_ISDIR(info.st_mode) and info.st_uid==0
lock=os.open(stage/'launch.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
fcntl.flock(lock,fcntl.LOCK_EX)
fd=os.open(stage/'.cancelled',os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600);os.close(fd)
s=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',u,'-pActiveState','-pMainPID','-pInvocationID','-pExecStart'],text=True,timeout=2).splitlines())
if s['ActiveState'] in ['active','activating','deactivating']:
 assert ${JSON.stringify('argv[]=/usr/bin/python3 -I -S -E -B '+remote.stage+'/browser-room-peer.py ;')} in s['ExecStart']
 expected=${JSON.stringify(remote.startup?.InvocationID??'')}
 assert not expected or s['InvocationID']==expected
 assert len(s['InvocationID'])==32
 subprocess.run(['systemctl','stop',u],check=True,timeout=12)
s=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',u,'-pActiveState','-pMainPID','-pControlGroup'],text=True,timeout=2).splitlines())
assert s['ActiveState'] in ['inactive','failed'] and s['MainPID']=='0'
g=s['ControlGroup'];p=pathlib.Path('/sys/fs/cgroup')/g.lstrip('/')/'cgroup.procs'
assert not g or not p.exists() or not p.read_text().strip()
print(json.dumps(dict(s,unit=u,stage=str(stage),cgroup_empty=True)))`;
}
export function sourceCleanupAccepted(receipt,registration){
 if(!receipt||!registration)return false;
 ownedSourceStopCode(registration); // Enforce the exact reserved stage/unit grammar.
 return receipt.unit===registration.unit&&receipt.stage===registration.stage&&
  ['inactive','failed'].includes(receipt.ActiveState)&&receipt.MainPID==='0'&&receipt.cgroup_empty===true;
}
export async function readSourceCleanup(out,registration){
 try{
  const {readFile}=await import('node:fs/promises');
  return sourceCleanupAccepted(JSON.parse(await readFile(out+'/source-cleanup.json')),registration);
 }catch{return false;}
}
export async function finishAndCloseSource(source,finish){
 const result={finish_attempted:finish,finish_ok:null,cleanup_ok:false};
 try{if(finish){result.value=await source.finish();result.finish_ok=true;}}
 catch{result.finish_ok=false;}
 finally{try{await source.close();result.cleanup_ok=true;}catch{result.cleanup_ok=false;}}
 return result;
}
