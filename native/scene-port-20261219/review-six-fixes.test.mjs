// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only, without live sources, GPU, stream keys or broadcasting.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {startupGate} from './startup-gate.mjs';
import {rendererBuildBinding} from './renderer-build-binding.mjs';
import {NativePacketInbox} from './native-packet-inbox-10fps-20261218.mjs';
import {finishAndCloseSource} from './source-cleanup.mjs';
const code=name=>readFile(new URL('./'+name,import.meta.url),'utf8');

test('live source staging independently verifies production cutoff and reserves both stop intervals',async()=>{
 const stager=await code('stage-native-scene-peer.py'),body=await code('native-source-peer-body.py'),controller=await code('run-native-live-trial.mjs');
 assert.match(stager,/verifyLiveProduction\(process.argv\[1\]\)/);
 assert.match(stager,/checked\['stage'\]==/);
 assert.match(stager,/production_cutoff_utc.*checked\['cutoff'\]/);
 assert.match(stager,/runtime=source_runtime\(cutoff,time.time\(\),runtime\)/);
 assert.match(stager,/RuntimeMaxSec='\+str\(runtime\)/);
 assert.match(body,/whole_end=min\(whole_end,time.monotonic\(\)\+cutoff-time.time\(\)-12\)/);
 assert.match(body,/deadline.end=min\(deadline.end,whole_end\)/);
 assert.match(controller,/2\*trial.unit.stop_seconds\+2/);
});
test('live preparation validates proof before mkdir and CLI forwards the explicit argument',async()=>{
 const live=await code('prepare-native-live-trial.mjs');
 assert(live.indexOf('const prior=JSON.parse')<live.indexOf('const out=await mkdtemp'));
 assert.match(live,/prepareNativeLiveTrial\(process.argv\[2\],\{priorProofPath:process.argv\[3\]\}\)/);
});
test('media helpers block cache reads as well as writes and suppress native credential logging',async()=>{
 for(const name of ['local-media-client.mjs','prepare-native-live-trial.mjs'])assert.match(await code(name),/pycache_prefix=\/proc\/ambient-room-no-bytecode/);
 const sender=await code('native-live-sender.py'),peer=await code('local-media-peer.py');
 assert.match(peer,/sys.pycache_prefix=='\/proc\/ambient-room-no-bytecode'/);
 assert.match(sender,/getattr\(module,'__cached__',None\)/);
 assert.match(sender,/av.logging.set_level\(-8\)/);
 assert(sender.indexOf('failure_fd=quiet_native_stderr()')<sender.indexOf('try:main()'));
 assert.match(sender,/os.write\(failure_fd,b'/);
});

test('ready-before-BEGIN stalls expire at the original unit-entry +150s',()=>{
 for(const phase of ['worker_ready','local_media_begin','native_BEGIN_write','controller_begin_ack']){
  const entered=1000,deadline=entered+150000;let now=entered+130000,fire,delay,cleared=false,failure;
  const gate=startupGate(deadline,error=>{failure=error;},{now:()=>now,setTimer:(callback,ms)=>{fire=callback;delay=ms;return 7;},clearTimer:id=>{assert.equal(id,7);cleared=true;}});
  assert.equal(delay,20000,phase);now=deadline-1;assert.equal(cleared,false,phase);
  now=deadline;fire();assert.match(failure.message,/Original startup deadline/);
  assert.throws(()=>gate.begun(),/BEGIN exceeded/);gate.close();
 }
});
test('only completed BEGIN releases startup and a late BEGIN cannot restart it',()=>{
 let now=1000,cleared=0;
 const gate=startupGate(151000,()=>assert.fail('Must have disarmed after begin'),{now:()=>now,setTimer:()=>7,clearTimer:()=>{cleared++;}});
 now=150999;gate.begun();assert.equal(cleared,1);assert.throws(()=>gate.begun());gate.close();
 assert.throws(()=>startupGate(now,()=>{} ,{now:()=>now}),/Original startup deadline/);
});
test('worker and controller release startup only after their BEGIN handshakes',async()=>{
 const worker=await code('native-scene-worker.mjs'),controller=await code('run-native-live-trial.mjs');
 const release=worker.indexOf('setupTimer.begun()');
 assert(release>worker.indexOf('await localMedia.begin(origin)'));
 assert(release>worker.indexOf("await write(native.stdin,Buffer.from('BEGIN '"));
 assert(release>worker.indexOf('activeTimer=setTimeout'));
 assert(release>worker.indexOf("kind:'begun'"));
 assert.doesNotMatch(worker,/clearTimeout\(setupTimer\)/);
 assert(controller.indexOf('startup.begun()')>controller.indexOf('await encoder.begin('));
 assert.doesNotMatch(controller,/clearTimeout\(startup\)/);
});
test('frame binding changes with executable bytes, compiler identity or compile options',()=>{
 const config={binary:'/fixture/geometry',build:{complete:true,cleanup_accepted:true,candidate_sha256:'a'.repeat(64),tool:'/usr/bin/c++',tool_sha256:'b'.repeat(64),args:['-O2','fixture.cpp','-o','/fixture/geometry']}};
 const hash=c=>createHash('sha256').update(JSON.stringify({sources:{fixture:'source'},build:rendererBuildBinding(c)})).digest('hex');
 const initial=hash(config);
 for(const change of [{candidate_sha256:'c'.repeat(64)},{tool_sha256:'d'.repeat(64)},{args:['-O3','fixture.cpp','-o','/fixture/geometry']}])
  assert.notEqual(hash({...config,build:{...config.build,...change}}),initial);
 assert.throws(()=>rendererBuildBinding({...config,build:{...config.build,args:['-O2']}}));
 assert.throws(()=>rendererBuildBinding({...config,build:{...config.build,candidate_sha256:undefined}}));
});
test('both preparation manifests include executable/build binding and explicit prerequisites',async()=>{
 const local=await code('prepare-local-native.mjs'),live=await code('prepare-native-live-trial.mjs'),worker=await code('prepare-native-worker.mjs');
 for(const source of [local,live])assert.match(source,/build:rendererBuildBinding\(config\)/);
 for(const source of [local,live,worker])assert.match(source,/priorProofPath/);
 assert.doesNotMatch(worker,/native-live-packet-proof-[A-Za-z0-9]+/);
 assert.doesNotMatch(local,/accepted-audio-preview-[A-Za-z0-9]+/);
 assert.match(local,/grant.resources.renderer_assets.accepted_audio/);
 assert.match(local,/sha\(await readFile\(source\)\),accepted.sha256/);
 assert.match(worker,/sources\[priorProofPath\]=sha\(raw\)/);
});
test('stopped trials explicitly distinguish skipped finalisation from cleanup success',async()=>{
 let finalised=false;
 const ending=await finishAndCloseSource({finish:async()=>{finalised=true;},close:async()=>{}},false);
 assert.equal(finalised,false);assert.equal(ending.finish_attempted,false);assert.equal(ending.finish_ok,null);assert.equal(ending.cleanup_ok,true);
 const controller=await code('run-native-live-trial.mjs');
 assert.match(controller,/source_finalisation_attempted=ending.finish_attempted/);
 assert.match(controller,/source_finalisation_ok=ending.finish_ok/);
});
test('metadata rejects complete and fragmented overflow before record parsing',()=>{
 for(const chunks of [[Buffer.from('#'+'x'.repeat(16384)+'\n')],[Buffer.from('#'+'x'.repeat(8191)),Buffer.from('x'.repeat(8193)+'\n')],[Buffer.from('x'.repeat(16385))],[Buffer.from(' '.repeat(16385)+'\n')]]){
  const inbox=new NativePacketInbox({onPacket:()=>assert.fail('No video expected')});let parsed=0;inbox.record=()=>{parsed++;};
  assert.throws(()=>{for(const chunk of chunks)inbox.metadata(chunk);},/Metadata line limit/);assert.equal(parsed,0);
 }
 const exact=new NativePacketInbox({onPacket:()=>{}});let line;
 exact.record=text=>{line=text;};exact.metadata(Buffer.from('#'+'x'.repeat(16383)+'\n'));assert.equal(line.length,16384);
});
