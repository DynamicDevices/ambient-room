// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only: portable regressions, no GPU, remote observer or broadcast.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile,mkdtemp,writeFile,stat,chmod} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Writable} from 'node:stream';
import {linearSceneBackground} from './scene-background.mjs';
import {abortable,writeBytes,runCommand} from './finite-io.mjs';
import {readBroadcastAttempt} from './broadcast-attempt.mjs';
import {ownedSourceStopCode} from './source-cleanup.mjs';
import {localMediaClient} from './local-media-client.mjs';
const code=name=>readFile(new URL('./'+name,import.meta.url),'utf8');

test('live/dynamic encoding is equirectangular; perspective is diagnostic-only',async()=>{
 const native=await code('geometry-diagnostic.cpp'),profile=await code('native-scene-profile.hpp');
 assert.match(native,/perspectivePreview=argc==3&&ambient_profile::perspectivePreview\(argv\[1\]\)/);
 assert.match(native,/sceneEncode=dynamic\|\|perspectivePreview/);
 assert.match(profile,/return mode=="--scene-perspective-preview"/);
 // The five real C++ mode assertions execute separately in native-cpp.test.
});
test('ART5 transports the actual already-linear scene background exactly once',async()=>{
 const expected=[.029556834432,.036889450401,.052860647017];
 assert.deepEqual(linearSceneBackground({background:{toArray:()=>expected}}),expected);
 for(const values of [[.1,.2],[.1,NaN,.3],[.1,Infinity,.3],[-.1,.2,.3],[1.1,.2,.3]])
  assert.throws(()=>linearSceneBackground({background:{toArray:()=>values}}));
 const native=await code('geometry-diagnostic.cpp'),asset=await code('dynamic-scene.mjs');
 assert.match(asset,/Buffer.from\('ART5'\).*floats\(linearSceneBackground\(engine.scene\)\)/);
 assert.match(native,/if\(lit\)for\(auto& channel:background\)/);
 assert.match(native,/glClearColor\(background\[0\],background\[1\],background\[2\],1\)/);
});
test('abort releases both an initial gate and an in-flight packet wait',async()=>{
 for(let i=0;i<2;i++){
  const c=new AbortController(),reason=Error('fixture cutoff');
  const pending=abortable(new Promise(()=>{}),c.signal);c.abort(reason);
  await assert.rejects(pending,error=>error===reason);
 }
});
test('a blocked pipe drain is cancellable and cannot accept a later write',async()=>{
 const pipe=new Writable({highWaterMark:1,write(_bytes,_encoding,_done){}}),c=new AbortController();
 const pending=writeBytes(pipe,Buffer.alloc(10),c.signal);c.abort(Error('fixture cutoff'));
 await assert.rejects(pending);await assert.rejects(writeBytes(pipe,Buffer.alloc(1),c.signal));pipe.destroy();
});
test('asynchronous bootstrap cancellation kills and reaps its child',async()=>{
 const out=await mkdtemp(join(tmpdir(),'ambient-cancel-ci-')),pidFile=join(out,'pid');
 const c=new AbortController();
 const pending=runCommand(process.execPath,['-e',`require('fs').writeFileSync(process.argv[1],String(process.pid));process.on('SIGTERM',()=>{});setInterval(()=>{},1000)`,pidFile],{signal:c.signal,timeout:5000});
 // CI fixture waits for one explicit startup receipt, not a live resource poll.
 for(let i=0;i<100;i++){try{await stat(pidFile);break;}catch{await new Promise(r=>setTimeout(r,10));}}
 const pid=Number(await readFile(pidFile,'utf8'));c.abort(Error('fixture cutoff'));
 await assert.rejects(pending,/fixture cutoff/);assert.throws(()=>process.kill(pid,0),{code:'ESRCH'});
});
test('source bootstrap and exact cleanup share launch cancellation ordering',async()=>{
 const source=await code('local-source-connection.mjs'),stager=await code('stage-native-scene-peer.py');
 assert.doesNotMatch(source,/spawnSync/);assert.match(source,/runCommand\('\/usr\/bin\/python3'.*signal/);
 const stop=ownedSourceStopCode({stage:'/var/lib/ambient-room/diagnostics/browser-ten-minute-20261218-fixture',unit:'ambient-browser-ten-minute-20261218-fixture.service'});
 for(const text of [stop,stager]){assert.match(text,/launch.lock/);assert.match(text,/flock/);assert.match(text,/\.cancelled/);}
 assert(stop.indexOf("'.cancelled'")<stop.indexOf("['systemctl','show'"));
});
test('receiver acquisition aborted before local_ready reaps its owned child',{timeout:5000},async()=>{
 const out=await mkdtemp(join(tmpdir(),'ambient-media-startup-ci-')),tool=join(out,'startup-fixture.py');
 await writeFile(tool,`#!/usr/bin/python3
import json,os,pathlib,sys,time
config=json.loads(pathlib.Path(sys.argv[-1]).read_text())
(pathlib.Path(config['output'])/'fixture.pid').write_text(str(os.getpid()))
time.sleep(30)
`,{mode:0o700});await chmod(tool,0o700);
 const entry=new URL('./local-media-peer.py',import.meta.url).pathname;
 const config={output:out,sources:{[entry]:createHash('sha256').update(await readFile(entry)).digest('hex')}};
 await writeFile(join(out,'worker-config.json'),JSON.stringify(config));
 const grant={resources:{local_media_placement:{installed_pyav:{python:{path:tool}}}}},c=new AbortController();
 const pending=localMediaClient(config,grant,{signal:c.signal});pending.catch(()=>{});
 try{
  for(let i=0;i<100;i++){try{await stat(join(out,'fixture.pid'));break;}catch{await new Promise(r=>setTimeout(r,10));}}
  const pid=Number(await readFile(join(out,'fixture.pid'),'utf8'));
  c.abort(Error('fixture startup cutoff'));await assert.rejects(pending,/fixture startup cutoff/);
  assert.throws(()=>process.kill(pid,0),{code:'ESRCH'});
 }finally{c.abort(Error('fixture cleanup'));await pending.catch(()=>{});}
});
test('controller cancellation reaches source bootstrap before worker readiness',async()=>{
 const controller=await code('run-native-live-trial.mjs'),worker=await code('native-scene-worker.mjs'),media=await code('local-media-client.mjs');
 assert.match(controller,/cancellation.abort\(abortError\)/);
 assert.match(controller,/sourceConnection\(out,\{signal,cleanupSignal:cleanup.signal\}\)/);
 assert.match(worker,/await abortable\(allowed,signal\)/);
 assert.match(worker,/await abortable\(nativeReady,signal\)/);
 assert.match(media,/onAbort\(signal,error=>/);
 assert.match(media,/catch\(error\)\{await close\(\);throw error;/);
});
test('broadcast reporting is bound to the pre-open receipt, not successful ACKs',async()=>{
 const out=await mkdtemp(join(tmpdir(),'ambient-attempt-ci-'));
 const binding={digest:'a'.repeat(64),unit:'fixture.service',eventId:'fixture-event'};
 assert.equal(await readBroadcastAttempt(out,binding),null);
 const receipt={schema:1,broadcast_attempted:true,proposal_sha256:binding.digest,unit:binding.unit,event_id:binding.eventId,pid:1};
 await writeFile(join(out,'broadcast-attempt.json'),JSON.stringify(receipt),{mode:0o600});
 assert.equal(await readBroadcastAttempt(out,binding),true);
 assert.equal(await readBroadcastAttempt(out,{...binding,digest:'b'.repeat(64)}),null);
 const controller=await code('run-native-live-trial.mjs');
 assert.doesNotMatch(controller,/broadcast_attempted=true/);
 assert.match(controller,/result.broadcast_attempted=await readBroadcastAttempt/);
});
