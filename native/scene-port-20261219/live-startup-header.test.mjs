// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import {startupHeader} from './live-startup-header.mjs';
import {admitReadyWorker} from './native-worker-client.mjs';
test('startup accepts bounded SPS/PPS only, never scene or partial codec data',()=>{
 const header=Buffer.from('000000016742001f00000168ce','hex');
 assert.deepEqual(startupHeader('PORT_SCENE_CODEC_HEADER '+header.toString('hex')),header);
 for(const hex of ['', '0000016742', '00000168ce','000001674200000165ff00000168ce','10000001674200000168ce','00'.repeat(4097),'xyz'])assert.throws(()=>startupHeader('PORT_SCENE_CODEC_HEADER '+hex));
 for(const hex of ['00000001e742001f00000168ce','000000016742001f000001e8ce',header.toString('hex')+'0000016742001f',header.toString('hex')+'00000168ce'])assert.throws(()=>startupHeader('PORT_SCENE_CODEC_HEADER '+hex));
});
test('supervisor admission gates preparation, which finishes before media origin',async()=>{
 const ready={header:{kind:'worker_ready',native_ready_us:'1'},payload:Buffer.alloc(0)},order=[];
 let release;const hold=new Promise(resolve=>{release=resolve;});
 const running=admitReadyWorker({},ready,async()=>{order.push('verify');await hold;order.push('admitted');},async()=>{order.push('prepare');});
 await Promise.resolve();assert.deepEqual(order,['verify']);release();await running;
 order.push('origin');assert.deepEqual(order,['verify','admitted','prepare','origin']);
 let prepared=false;
 await assert.rejects(admitReadyWorker({},ready,async()=>{throw Error('refused');},async()=>{prepared=true;}),/refused/);
 assert.equal(prepared,false);
});
test('worker requires explicit admitted preparation before the original BEGIN',async()=>{
 const worker=await readFile(new URL('./native-scene-worker.mjs',import.meta.url),'utf8');
 const prepare=worker.indexOf('await localMedia.prepareLive(codecHeader)');
 assert(prepare>worker.indexOf("kind:'worker_ready'"));
 assert(prepare>worker.indexOf("if(h.kind==='prepare_live')"));
 assert(prepare<worker.indexOf("if(h.kind==='begin')"));
 assert(worker.includes('(!liveStartup||livePrepared)'));
 assert(worker.includes("const liveStartup=Boolean(config.live_production)&&config.mode===NATIVE10_MODE"));
 const peer=await readFile(new URL('./local-media-peer.py',import.meta.url),'utf8');
 assert(peer.includes('assert 0<=lag_ms<=2000'));assert(peer.includes("'frames':0"));
});
test('Python live header boundary and connection lifecycle (no actual network)',()=>{
 const run=spawnSync(process.env.AMBIENT_PYTHON??'python3',['-I','-S','-B',new URL('./test-live-startup-header.py',import.meta.url).pathname],{encoding:'utf8',timeout:15000,maxBuffer:16384});
 assert.equal(run.status,0,run.stderr);
});
