// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
export function ownedSourceStopCode(remote){
 assert(remote&&/^\/var\/lib\/ambient-room\/diagnostics\/browser-ten-minute-20261218-[a-z0-9_]+$/.test(remote.stage));
 assert.equal(remote.unit,'ambient-'+remote.stage.split('/').at(-1)+'.service');
 // A missing startup receipt cannot veto cleanup of the unique owned stage.
 // Independently bind the configured executable, then capture the real current
 // invocation; a known different invocation remains a refusal.
 return "import json,pathlib,subprocess;u="+JSON.stringify(remote.unit)+";s=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',u,'-pActiveState','-pMainPID','-pInvocationID','-pExecStart'],text=True).splitlines());\nif s['ActiveState'] in ['active','activating','deactivating']:\n assert "+JSON.stringify('argv[]=/usr/bin/python3 -B '+remote.stage+'/browser-room-peer.py ;')+" in s['ExecStart'];expected="+JSON.stringify(remote.startup?.InvocationID??'')+";assert not expected or s['InvocationID']==expected;assert len(s['InvocationID'])==32;subprocess.run(['systemctl','stop',u],check=True,timeout=12)\ns=dict(l.split('=',1) for l in subprocess.check_output(['systemctl','show',u,'-pActiveState','-pMainPID','-pControlGroup'],text=True).splitlines());assert s['ActiveState'] in ['inactive','failed'] and s['MainPID']=='0';g=s['ControlGroup'];p=pathlib.Path('/sys/fs/cgroup')/g.lstrip('/')/'cgroup.procs';assert not g or not p.exists() or not p.read_text().strip();print(json.dumps(s))";
}
export async function finishAndCloseSource(source,finish){
 const result={finish_ok:!finish,cleanup_ok:false};
 try{if(finish){result.value=await source.finish();result.finish_ok=true;}}
 catch{result.finish_ok=false;}
 finally{try{await source.close();result.cleanup_ok=true;}catch{result.cleanup_ok=false;}}
 return result;
}
