// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import {spawn} from 'node:child_process';
import {once} from 'node:events';

export function onAbort(signal,stop){
 if(!signal)return ()=>{};
 const cancel=()=>stop(signal.reason??Error('Operation aborted'));
 if(signal.aborted){cancel();return ()=>{};}
 signal.addEventListener('abort',cancel,{once:true});
 return ()=>signal.removeEventListener('abort',cancel);
}
export function abortable(promise,signal){
 if(!signal)return promise;
 return new Promise((resolve,reject)=>{
  const off=onAbort(signal,reject);
  Promise.resolve(promise).then(value=>{off();if(signal.aborted)reject(signal.reason);else resolve(value);},error=>{off();reject(error);});
 });
}
export async function writeBytes(stream,bytes,signal){
 signal?.throwIfAborted();
 if(!stream.write(bytes))await once(stream,'drain',{signal});
 signal?.throwIfAborted();
}
// Reap the exact child even when it ignores TERM. A command's own local process
// group includes its SSH subprocess, never any unrelated process or remote unit.
export async function terminateChild(child,{group=false}={}){
 const kill=signal=>{try{if(group&&child.pid)process.kill(-child.pid,signal);else child.kill(signal);}catch(e){if(e.code!=='ESRCH')throw e;}};
 if(child.exitCode!==null||child.signalCode!==null){if(group)kill('SIGKILL');return;}
 const closed=new Promise(resolve=>{child.once('close',resolve);child.once('error',resolve);});
 kill('SIGTERM');const timer=setTimeout(()=>kill('SIGKILL'),250);timer.unref();
 try{await closed;}finally{clearTimeout(timer);if(group)kill('SIGKILL');}
}
export function deadlineSignal(deadlineMonoMs){
 const controller=new AbortController();
 const timer=setTimeout(()=>controller.abort(Error('Original absolute cleanup deadline')),Math.max(1,deadlineMonoMs-Number(process.hrtime.bigint()/1000n)/1000));
 timer.unref();return {signal:controller.signal,close:()=>clearTimeout(timer)};
}
export async function runCommand(tool,args,{input,timeout=20000,maxBuffer=65536,signal,env}={}){
 signal?.throwIfAborted();
 const child=spawn(tool,args,{detached:true,stdio:['pipe','pipe','pipe'],env});
 let failure=null,stdout=[],stderr=[],outBytes=0,errBytes=0;
 const closed=new Promise(resolve=>{child.once('close',(status,signal)=>resolve({status,signal}));});
 const fail=error=>{failure??=error;void terminateChild(child,{group:true});};
 child.once('error',fail);child.stdin.on('error',fail);
 child.stdout.on('data',bytes=>{outBytes+=bytes.length;if(outBytes>maxBuffer)fail(Error('Command stdout bound'));else stdout.push(bytes);});
 child.stderr.on('data',bytes=>{errBytes+=bytes.length;if(errBytes>maxBuffer)fail(Error('Command stderr bound'));else stderr.push(bytes);});
 const off=onAbort(signal,fail),timer=setTimeout(()=>fail(Error('Command deadline')),timeout);
 child.stdin.end(input);
 try{
  const result=await closed;if(failure)throw failure;
  return {...result,stdout:Buffer.concat(stdout),stderr:Buffer.concat(stderr)};
 }finally{clearTimeout(timer);off();}
}
