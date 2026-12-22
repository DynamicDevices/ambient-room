// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Original state translation and native GPU/VAAPI share ONE resource cgroup.
// DEV is AF_UNIX-only. Live requires a separately verified exact production
// grant/unit; no browser, source activation or replacement audio.
import assert from 'node:assert/strict';
import {readFile,writeFile,readlink} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import {verify,sha,processProof} from './guarded-unit.mjs';
import {verifyLiveProduction} from './live-production-authority.mjs';
import {sceneState} from './scene-state.mjs';
import {loadTextureFonts} from './texture-raster.mjs';
import {dynamicScene} from './dynamic-scene.mjs';
import {NativeLiveAdmission} from './native-live-admission.mjs';
import {Native20PacketInbox,Native10PacketInbox} from './native-20fps-packets.mjs';
import {sampleNativeClock} from './native-clock-sample.mjs';
import {localMediaClient} from './local-media-client.mjs';
import {startupHeader} from './live-startup-header.mjs';
import {PacketDecoder,encodePacket,remoteNowBounds,qualificationLimits,frameDurationUs,NATIVE10_MODE} from '../../scripts/browser-room-transport.mjs';
import {FourReplyInbox} from './four-reply-inbox-20261218.mjs';
import {abortable,writeBytes,terminateChild} from './finite-io.mjs';
import {startupGate} from './startup-gate.mjs';

const config=JSON.parse(await readFile(process.argv[2]));
const cancellation=new AbortController(),signal=cancellation.signal;
// Go/esbuild otherwise sizes itself from host CPUs, not this 1CPU/Tasks32
// unit. Tighten compiler concurrency; do not increase the shared task limit.
process.env.GOMAXPROCS='1';
const limits=qualificationLimits(config.mode),monoUs=()=>process.hrtime.bigint()/1000n,monoMs=()=>Number(monoUs())/1000;
const frameUs=frameDurationUs(config.mode),fps=1000000/frameUs;
let native,engine,localMedia=null,failure=null,origin=null,admission=null,ready=false,drained=false,finishSent=false,submitted=0,encoded=0,acked=0;
const rows=new Map(),commands=new FourReplyInbox(new PacketDecoder());
const timing={frames:0,translation_total_ms:0,translation_max_ms:0,encoded_wait_max_ms:0,last:[]};
let lines='',nativeStderr='',nativeDone,setupTimer,activeTimer,wholeTimer,grant,codecHeader=null,livePrepared=false;
let drainResolve,drainReject;
const drainReady=new Promise((a,b)=>{drainResolve=a;drainReject=b;});drainReady.catch(()=>{});
const save=(name,value)=>writeFile(config.output+'/'+name,JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
function fatal(e){failure??=e;cancellation.abort(failure);drainReject(failure);commands.fail(failure);native?.stdin.destroy();if(native)void terminateChild(native);}
const finiteLiveStop=()=>fatal(Error('Finite live sender stop'));
if(config.live_production){process.once('SIGTERM',finiteLiveStop);process.once('SIGINT',finiteLiveStop);}
const write=(stream,bytes)=>writeBytes(stream,bytes,signal);
const send=(header,payload)=>write(process.stdout,encodePacket(header,payload));
const resources=async()=>{
 const cg=(await readFile('/proc/self/cgroup','utf8')).split('\n').find(line=>line.startsWith('0::/'));assert(cg,'Unified resource cgroup required');const base='/sys/fs/cgroup'+cg.slice(3);
 const result={};for(const key of ['memory.peak','memory.swap.current','pids.peak','memory.events','cpu.stat'])result[key]=(await readFile(base+'/'+key,'utf8')).trim();
 assert(+result['memory.peak']<=536870912&&+result['pids.peak']<=32);assert.equal(result['memory.swap.current'],'0');return result;
};
async function nativeProof(){
 assert.equal((await readFile('/proc/'+native.pid+'/cgroup','utf8')),(await readFile('/proc/self/cgroup','utf8')),'State and GPU must share resource budget');
 assert.equal(await readlink('/proc/'+native.pid+'/ns/user'),await readlink('/proc/self/ns/user'));
 return processProof(native.pid,config.binary,config.build.candidate_sha256);
}
async function complete(){
 assert(finishSent&&drained&&encoded===limits.frames&&acked===limits.frames&&rows.size===0);
 const proof=admission.finish(limits.frames),usage=await resources();
 await write(native.stdin,Buffer.from('FINISH\n'));native.stdin.end();const [code,exitSignal]=await abortable(nativeDone,signal);assert.equal(code,0,'Native exit signal='+exitSignal);
 // The executable emits final geometry/lighting diagnostics after its drain
 // marker. Keep the metadata parser alive through close, then seal it once.
 const packets=inbox.finish(limits.frames);
 const localAcceptance=localMedia?await localMedia.finish(limits.frames):null;
 const result={complete:true,mode:config.mode,frames:encoded,source_admitted:true,synthetic:config.synthetic===true,actual_media_acceptance:false,packets,admission:proof,local_acceptance:localAcceptance,resources:usage,timing,origin_us:String(origin)};
 await save('worker-result.json',result);await send({schema:1,kind:'worker_complete',result});
}
const PacketInbox=config.mode===NATIVE10_MODE?Native10PacketInbox:Native20PacketInbox;
const inbox=new PacketInbox({onPacket:packet=>{
 try{
  const row=rows.get(packet.sequence);assert(row&&packet.sequence===encoded);row.packet=packet;
  publish(row);
 }catch(e){fatal(e);}
}});
function publish(row){
 if(!row.drawn||!row.packet||row.published)return;
 row.published=true;
 const bytes=row.packet.payload;
 const keyframe=bytes.some((v,i,b)=>i>=3&&b[i-3]===0&&b[i-2]===0&&b[i-1]===1&&(v&31)===5);
 const frame=admission.encoded({sequence:row.sequence,payload:bytes,keyframe,stateWireSha256:row.wireHash});
 const encodedWait=monoMs()-row.writtenAt;timing.encoded_wait_max_ms=Math.max(timing.encoded_wait_max_ms,encodedWait);timing.last.push({sequence:row.sequence,translation_ms:row.translationMs,encoded_wait_ms:encodedWait,output_lag_ms:frame.output_lag_ms});if(timing.last.length>4)timing.last.shift();
 encoded++;
 // Pause native output on backpressure; the admission row remains outstanding
 // until a separate, exact target acknowledgement, not merely encoder output.
 native.stdout.pause();
 const accepted=localMedia?localMedia.admit(frame).then(ack=>{row.localAck=ack;return ack;}):Promise.resolve(null);
 accepted.then(ack=>send({schema:1,kind:'encoded',video:frame.header,state_wire_sha256:row.wireHash,output_lag_ms:frame.output_lag_ms,local_ack:ack},frame.payload)).then(()=>native.stdout.resume(),fatal);
}
async function inputGate(){
 process.stderr.write('PORT_SCENE_GATE_READY\n');
 // Consume only the fixed initial gate, retaining any following binary bytes.
 let gate=Buffer.alloc(0);
 const listener=data=>{
  try{
   if(gate!==null){gate=Buffer.concat([gate,data]);assert(gate.length<=16777216);const at=gate.indexOf(10);if(at<0){assert(gate.length<=8);return;}assert.equal(gate.subarray(0,at).toString(),'GONATIVE');const rest=gate.subarray(at+1);gate=null;gateResolve();if(rest.length)commands.push(rest);}
   else commands.push(data);
   if(commands.fatal)fatal(commands.fatal);
  }catch(e){fatal(e);gateReject(e);}
 };
 let gateResolve,gateReject;const allowed=new Promise((a,b)=>{gateResolve=a;gateReject=b;});
 process.stdin.on('data',listener);process.stdin.on('error',fatal);process.stdin.on('end',()=>{if(!finishSent)fatal(Error('Controller ended before full finite completion'));});
 await abortable(allowed,signal);
}
try{
 if(config.live_production){const selected=await verifyLiveProduction(process.argv[2],{insideUnit:true,signal});Object.assign(config,selected.config);grant=selected.grant;}
 const remaining=config.local_deadline_us?Number(BigInt(config.local_deadline_us)-monoUs())/1000:Infinity;
 wholeTimer=setTimeout(()=>fatal(Error('Native worker whole-job deadline')),Math.min(config.mode==='diagnostic'?170000:770000,remaining));
 const startupDeadline=config.live_production?Number(BigInt(config.live_startup_deadline_us))/1000:config.local_admission?Number(BigInt(config.local_deadline_us))/1000-(config.mode==='diagnostic'?180000:780000)+150000:monoMs()+150000;
 assert(startupDeadline>monoMs(),'Original local startup deadline exceeded');
 setupTimer=startupGate(Math.min(monoMs()+150000,startupDeadline),fatal);
 await inputGate();grant=config.live_production?(await verifyLiveProduction(process.argv[2],{insideUnit:true,signal})).grant:await verify({signal});
 assert(Date.now()+(config.live_production?0:780000)<Date.parse(grant.authority.expires_at));
 for(const [path,hash]of Object.entries(config.sources)){signal.throwIfAborted();assert.equal(sha(await readFile(path)),hash,path);}
 assert.equal(sha(await readFile(config.binary)),config.build.candidate_sha256);
 if(config.local_admission)localMedia=await localMediaClient(config,grant,{signal});
 engine=await sceneState(config.sources,{productionConfigPath:config.live_production?process.argv[2]:null,signal});const fonts=await loadTextureFonts(config.sources),scene=dynamicScene(engine,fonts,{fps});signal.throwIfAborted();
 const assetPath=config.output+'/worker-scene.bin';await writeFile(assetPath,scene.asset,{flag:'wx',mode:0o600});
 const liveStartup=Boolean(config.live_production)&&config.mode===NATIVE10_MODE;
 const mode=liveStartup?'--scene-live-native10-startup':config.mode===NATIVE10_MODE?'--scene-live-native10-qualification':config.mode==='diagnostic'?'--scene-live-diagnostic':'--scene-live-qualification';
 signal.throwIfAborted();native=spawn(config.binary,[mode,assetPath],{stdio:['pipe','pipe','pipe']});nativeDone=once(native,'close');nativeDone.catch(fatal);
 native.once('error',fatal);native.stdin.on('error',fatal);
 native.stdout.on('data',bytes=>{try{inbox.video(bytes);}catch(e){fatal(e);}});
 let nativeReadyResolve,nativeReadyReject;const nativeReady=new Promise((a,b)=>{nativeReadyResolve=a;nativeReadyReject=b;});nativeReady.catch(()=>{});
 let gateSent;
 native.stderr.on('data',bytes=>{
  try{
   nativeStderr+=bytes.toString();assert(Buffer.byteLength(nativeStderr)<=1048576,'Bounded native diagnostics');
   inbox.metadata(bytes);lines+=bytes.toString();let at;
   while((at=lines.indexOf('\n'))!==-1){const line=lines.slice(0,at);lines=lines.slice(at+1);
    if(line==='PORT_SCENE_GATE_READY'){
     nativeProof().then(async proof=>{await save('worker-native-admission.json',proof);gateSent=monoUs();await write(native.stdin,Buffer.from('GONATIVE\n'));},fatal);
    }else if(line.startsWith('PORT_SCENE_CODEC_HEADER ')){
     assert(liveStartup&&codecHeader===null&&origin===null,'Once-only production codec header');codecHeader=startupHeader(line);
    }else if(line.startsWith('PORT_SCENE_ENCODER_READY ')){
     const tick=BigInt(line.slice('PORT_SCENE_ENCODER_READY '.length));assert(gateSent!==undefined&&tick>=gateSent&&tick<=monoUs(),'Shared monotonic axis required');nativeReadyResolve(tick);
    }else if(line.startsWith('PORT_STATE_DRAWN ')){
     const id=Number(line.slice('PORT_STATE_DRAWN '.length)),row=rows.get(id);assert(row&&!row.drawn);row.drawn=true;publish(row);
    }else if(line==='PORT_SCENE_ENCODE_DRAINED'){drained=true;drainResolve();}
   }
  }catch(e){nativeReadyReject(e);fatal(e);}
 });
 nativeDone.then(()=>{if(!finishSent){const e=Error('Native child exited before complete admission');nativeReadyReject(e);fatal(e);}});
 const nativeTick=await abortable(nativeReady,signal);
 // Report native readiness without credential use or network startup. The
 // controller must finish supervisor admission before requesting preparation.
 if(liveStartup)assert(localMedia&&codecHeader);
 ready=true;
 await save('worker-translation.json',{sources:{...engine.sources,...fonts.sources},translation_sha256:engine.translation_sha256,asset_sha256:sha(scene.asset),counts:scene.counts});
 await send({schema:1,kind:'worker_ready',native_ready_us:String(nativeTick),worker_ready_us:String(monoUs()),asset_sha256:sha(scene.asset),counts:scene.counts,synthetic:config.synthetic===true,live_prepare_required:liveStartup});
 while(!failure){
  const {header:h,payload}=await commands.next();assert.equal(h.schema,1);
  assert(Date.now()<Date.parse(grant.authority.expires_at),'Absolute approval expiry');
  if(h.kind==='prepare_live'){
   assert(liveStartup&&ready&&!livePrepared&&origin===null&&payload.length===0);
   await localMedia.prepareLive(codecHeader);livePrepared=true;
   await send({schema:1,kind:'worker_live_prepared',frames:0});
  }else if(h.kind==='begin'){
   assert(ready&&(!liveStartup||livePrepared)&&origin===null&&payload.length===0);origin=BigInt(h.origin_us);assert(origin>=nativeTick&&origin<=monoUs()&&monoUs()-origin<=2000000n);
   // The controller measures the guest exchange on this SAME hrtime axis.
   const clock=h.clock;assert(clock&&clock.anchorMonoMs<=monoMs());
   const clockNow=()=>remoteNowBounds(clock,sampleNativeClock());clockNow();
   admission=new NativeLiveAdmission({rendererBindingSha256:h.renderer_binding_sha256,originMonoMs:Number(origin)/1000,monoNow:monoMs,clockNow,mode:config.mode});
   if(localMedia)await localMedia.begin(origin);
   await write(native.stdin,Buffer.from('BEGIN '+origin+'\n'));
   // Match original VideoAdmission exactly: only the long mode has a separate
   // active-completion cutoff (602s). Diagnostic 16s is MEDIA length, not an
   // additional 16s execution deadline; its 320-frame/2s-lag/whole gates apply.
   if(config.mode!=='diagnostic')activeTimer=setTimeout(()=>fatal(Error('Native worker active deadline')),limits.activeMs);
   await send({schema:1,kind:'begun',origin_us:String(origin)});
   setupTimer.begun();
  }else if(h.kind==='frame'){
   assert(admission&&submitted<limits.frames&&h.sequence===submitted);
   const staged=admission.stage(payload,h.playback??null);assert.equal(staged.sequence,submitted);
   const due=Number(origin)/1000+submitted*frameUs/1000;while(monoMs()<due)await delay(Math.max(1,due-monoMs()),undefined,{signal});
   const started=monoMs(),draw=admission.beforeDraw(submitted,(snapshot,seconds,playback)=>scene.frame(snapshot,seconds,playback)),translated=monoMs()-started;
   timing.frames++;timing.translation_total_ms+=translated;timing.translation_max_ms=Math.max(timing.translation_max_ms,translated);
   rows.set(submitted,{sequence:submitted,wireHash:draw.state_wire_sha256,drawn:false,published:false,translationMs:translated,writtenAt:monoMs()});submitted++;
   await write(native.stdin,draw.wire);
  }else if(h.kind==='ack'){
   assert(payload.length===0);const row=rows.get(h.sequence);assert(row?.published);
   if(localMedia)assert.deepEqual(row.localAck,{sequence:h.sequence,pts_us:h.pts_us,lag_ms:h.lag_ms},'Only actual local receiver/writer ACK releases a slot');
   admission.targetAck(h);rows.delete(h.sequence);acked++;
   if(acked===limits.frames)clearTimeout(activeTimer);
  }else if(h.kind==='finish'){
   assert(payload.length===0&&h.frames===limits.frames&&acked===limits.frames);finishSent=true;
   // Stdout packets and stderr drain proof are separate pipes. A final target
   // ACK may arrive first; await the real marker instead of assuming ordering.
   await drainReady;await complete();break;
  }else throw Error('Unknown native worker operation');
 }
 if(failure)throw failure;commands.end();
}catch(e){
 fatal(e);process.exitCode=1;
 // Keep the FIRST refusal's safe timing evidence even if pipe shutdown caused
 // the surrounding await to reject with a different error. Never save values.
 const refusal=failure??e;
 await save('worker-failure.json',{complete:false,error:String(refusal.message).slice(0,2000),freshness:refusal.freshness??null,submitted,encoded,acked,timing,resources:await resources().catch(()=>null),origin_us:origin===null?null:String(origin),synthetic:config.synthetic===true}).catch(()=>{});
 process.stderr.write('NATIVE_WORKER_FAILED '+String(e.message).slice(0,1000)+'\n');
}finally{
 setupTimer?.close();clearTimeout(activeTimer);clearTimeout(wholeTimer);engine?.dispose();
 if(native)await terminateChild(native);
 if(localMedia)await localMedia.close().catch(()=>{});
 await writeFile(config.output+'/worker-native.stderr',nativeStderr,{flag:'wx',mode:0o600}).catch(()=>{});
 process.removeListener('SIGTERM',finiteLiveStop);process.removeListener('SIGINT',finiteLiveStop);
 process.stdin.destroy();
}
