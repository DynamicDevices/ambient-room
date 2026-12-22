// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only, without broker, credentials, GPU or transmission.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {admitReadyWorker} from './native-worker-client.mjs';
import {runCommand} from './finite-io.mjs';
test('slow supervisor verification completes before media origin or begin',async()=>{
 let release,now=0,origin=null,verified=false;
 const hold=new Promise(resolve=>{release=resolve;});
 const running=(async()=>{
  await admitReadyWorker({}, {header:{kind:'worker_ready',native_ready_us:'1'},payload:Buffer.alloc(0)},async()=>{await hold;now+=20000;verified=true;});
  assert(verified);origin=now;
  for(let i=0;i<3;i++){now=origin+i*50;assert(now-origin-i*50<=2000);}
 })();
 await Promise.resolve();assert.equal(origin,null);release();await running;assert.equal(origin,20000);
 const controller=await readFile(new URL('./run-native-live-trial.mjs',import.meta.url),'utf8');
 const ready=controller.slice(controller.indexOf('onReady:async'),controller.indexOf('},async encoder=>'));
 assert.match(ready,/await verifyLiveProduction/);assert.match(ready,/await processProof/);
 const frames=controller.slice(controller.indexOf('onAccepted:async'));
 assert.doesNotMatch(frames,/verifyLiveProduction|processProof/);
 assert.match(controller,/shutdown_reserve_started=true;stop\('work-window-elapsed'\)/);
 assert.doesNotMatch(controller,/stop\('signed-trial-cutoff'\)|result\.cutoff_reached=/);
 const client=await readFile(new URL('./native-worker-client.mjs',import.meta.url),'utf8');
 assert(client.indexOf('await admitReadyWorker(identity,ready,onReady,async()=>')<client.indexOf('const api='));
});
test('real Paho imports under the exact isolated no-site source flags',async()=>{
 const path=new URL('./test-source-paho-loader.py',import.meta.url).pathname;
 const r=await runCommand('python3',['-I','-S','-E','-B',path],{timeout:10000});
 assert.equal(r.status,0,r.stderr.toString());assert.match(r.stderr.toString(),/Ran 4 tests/);
});
