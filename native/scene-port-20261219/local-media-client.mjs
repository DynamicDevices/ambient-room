// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Original local receiver handoff, inside the native worker's SAME cgroup.
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {processProof,sha} from './guarded-unit.mjs';
import {PacketDecoder,encodePacket} from '../../scripts/browser-room-transport.mjs';
import {localFrameWriter} from './local-frame-packets.mjs';
import {FourReplyInbox} from './four-reply-inbox-20261218.mjs';
import {abortable,onAbort,writeBytes,terminateChild} from './finite-io.mjs';
export async function localMediaClient(config,grant,{signal}={}){
 signal?.throwIfAborted();
 const tool=grant.resources.local_media_placement.installed_pyav.python;
 const live=config.live_production;
 // The live entrypoint independently verifies its exact production signature,
 // unit, cutoff, source closure and credential boundary before any connection.
 // Mere presence of this config flag never grants production authority.
 const entry=import.meta.dirname+(live?'/native-live-sender.py':'/local-media-peer.py');
 assert.equal(config.sources[entry],sha(await readFile(entry)),'Exact media entrypoint binding required');
 // /proc's root cannot contain this cache directory. -X takes precedence
 // over inherited PYTHONPYCACHEPREFIX; -B alone would still READ old caches.
 const pythonArgs=['-I','-S','-E','-B','-X','pycache_prefix=/proc/ambient-room-no-bytecode'];
 const args=live?[...pythonArgs,entry,config.output+'/worker-config.json']:[...pythonArgs,entry,'--accept',config.output+'/worker-config.json'];
 signal?.throwIfAborted();
 const child=spawn(tool.path,args,{stdio:['pipe','pipe','pipe']}),closed=once(child,'close'),inbox=new FourReplyInbox(new PacketDecoder());closed.catch(()=>{});
 let done=false,stderr='';child.stdout.on('data',x=>inbox.push(x));child.stderr.on('data',x=>{stderr=(stderr+x.toString()).slice(-8192);});child.once('error',e=>inbox.fail(e));child.stdin.on('error',e=>inbox.fail(e));child.once('close',()=>{if(!done)inbox.fail(Error('Original local receiver exited: '+stderr.slice(-1000)));});
 const off=onAbort(signal,error=>{inbox.fail(error);child.stdin.destroy();void terminateChild(child);});
 const write=(h,p=Buffer.alloc(0))=>writeBytes(child.stdin,encodePacket(h,p),signal);
 const writeFrame=localFrameWriter(write);
 const next=()=>{const p=abortable(inbox.next(),signal);p.catch(()=>{});return p;};
 const close=async()=>{off();await terminateChild(child);await writeFile(config.output+'/local-admission.stderr',stderr,{flag:'wx',mode:0o600});};
 try{
 const ready=await next();assert.equal(ready.header.kind,'local_ready');assert.equal(ready.header.pid,child.pid);
 const identity=await processProof(child.pid,tool.path,tool.sha256);
 assert.equal(await readFile('/proc/'+child.pid+'/cgroup','utf8'),await readFile('/proc/self/cgroup','utf8'));
 await writeFile(config.output+'/local-admission-process.json',JSON.stringify(identity,null,2)+'\n',{flag:'wx',mode:0o600});
 return {
  identity,
  async prepareLive(header){
   assert(live&&Buffer.isBuffer(header)&&header.length>0&&header.length<=4096);
   const reply=next();await write({schema:1,kind:'prepare_live'},header);
   const r=await reply;assert.equal(r.header.kind,'local_live_prepared');
   assert.equal(r.header.header_sha256,sha(header));assert.equal(r.header.frames,0);
  },
  async begin(origin){const reply=next();await write({schema:1,kind:'begin',origin_us:String(origin)});const r=await reply;assert.equal(r.header.kind,'local_begun');assert.equal(r.header.origin_us,String(origin));},
  async admit(frame){
   const reply=next();
   await writeFrame(frame);
   const r=await reply;assert.equal(r.header.kind,'local_ack');const ack=r.header.ack;
   assert.equal(ack.sequence,frame.header.sequence);assert.equal(ack.pts_us,frame.header.pts_us);assert(Number.isFinite(ack.lag_ms)&&ack.lag_ms>=0&&ack.lag_ms<=2000);return ack;
  },
  async finish(frames){const reply=next();await write({schema:1,kind:'finish',frames});const r=await reply;assert.equal(r.header.kind,'local_complete');assert.equal(r.header.result.frames,frames);done=true;child.stdin.end();const[code]=await abortable(closed,signal);assert.equal(code,0,stderr);return r.header.result;},
  close
 };
 }catch(error){await close();throw error;}
}
