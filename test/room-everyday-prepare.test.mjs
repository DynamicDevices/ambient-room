// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {Worker as NodeWorker} from 'node:worker_threads';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {prepareEverydayPcm16} from '../public/room-everyday-prepare.js';
import {everydayTrack,decodeEverydayPcm} from '../public/room-everyday-pcm.js';

function workerFactory(state,mode){return ()=>{
  const worker=new NodeWorker(new URL('./fixtures/everyday-audio-worker.mjs',import.meta.url),{workerData:{mode}});
  const adapter={postMessage:value=>worker.postMessage(value),terminate:()=>{state.terminations++;void worker.terminate();}};
  worker.on('message',data=>adapter.onmessage?.({data}));worker.on('error',error=>adapter.onerror?.(error));
  return adapter;
};}

test('real worker delivers byte-exact accepted stereo with no rearrangement or normalization',async()=>{
  const state={terminations:0};
  const samples=await prepareEverydayPcm16({createWorker:workerFactory(state)});
  assert.equal(state.terminations,1);assert.equal(samples.length,everydayTrack.frames*2);
  const wav=await readFile(new URL('../public/after-the-workbench.wav',import.meta.url));
  assert.equal(createHash('sha256').update(wav).digest('hex'),everydayTrack.sha256);
  const expected=new DataView(wav.buffer,wav.byteOffset+44,wav.length-44);
  for(let i=0;i<samples.length;i++)assert.equal(samples[i],expected.getInt16(i*2,true));
  assert.equal(samples[0],0);assert.equal(samples.at(-1),0);
});

test('actual worker rejects corrupt, oversized, short and failed downloads and terminates',async()=>{
  for(const mode of ['corrupt','oversized','short','http']){
    const state={terminations:0};
    await assert.rejects(prepareEverydayPcm16({createWorker:workerFactory(state,mode)}),/Invalid everyday worker reply/);
    assert.equal(state.terminations,1);
  }
});

test('cancelled preparation never starts and malformed/error/timeout replies release the worker',async()=>{
  const cancelled=new AbortController();cancelled.abort();let starts=0;
  await assert.rejects(prepareEverydayPcm16({signal:cancelled.signal,createWorker:()=>{starts++;}}),{name:'AbortError'});
  assert.equal(starts,0);
  for(const mode of ['abort','malformed','error','timeout']){
    const abort=new AbortController();let worker,expire,terminations=0;
    const pending=prepareEverydayPcm16({signal:abort.signal,clock:{later:fn=>{expire=fn;return 1;},cancel:()=>{}},
      createWorker:()=>worker={postMessage(){},terminate(){terminations++;}}});
    if(mode==='abort')abort.abort();else if(mode==='malformed')worker.onmessage({data:{kind:'everyday-pcm-v1',rate:48000,buffer:new ArrayBuffer(2)}});
    else if(mode==='error')worker.onerror();else expire();
    await assert.rejects(pending);assert.equal(terminations,1);
    assert.equal(worker.onmessage,null);assert.equal(worker.onerror,null);
  }
});

test('decoder refuses arbitrary or changed WAV bytes',async()=>{
  await assert.rejects(decodeEverydayPcm(new ArrayBuffer(44)),/size/);
  const wav=await readFile(new URL('../public/after-the-workbench.wav',import.meta.url));
  const bytes=wav.buffer.slice(wav.byteOffset,wav.byteOffset+wav.length);new Uint8Array(bytes)[22]=1;
  await assert.rejects(decodeEverydayPcm(bytes),/digest/);
});
