// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {Worker as NodeWorker} from 'node:worker_threads';
import {createHash} from 'node:crypto';
import {prepareChristmasPcm16} from '../public/room-christmas-prepare.js';
import {makeSeasonalSoundtrack,prepareSeasonalSoundtrack} from '../public/room-seasonal-audio.js';
import {renderChristmasSoundtrackWav} from '../soundtrack-christmas.mjs';

test('real worker transfers the unchanged original PCM and always terminates',async()=>{
  let terminations=0;
  const samples=await prepareChristmasPcm16({createWorker:()=>{
    const worker=new NodeWorker(new URL('./fixtures/christmas-audio-worker.mjs',import.meta.url));
    const adapter={postMessage:value=>worker.postMessage(value),terminate:()=>{terminations++;void worker.terminate();}};
    worker.on('message',data=>adapter.onmessage?.({data}));worker.on('error',error=>adapter.onerror?.(error));
    return adapter;
  }});
  assert.ok(samples instanceof Int16Array);assert.equal(terminations,1);
  const expected=renderChristmasSoundtrackWav().subarray(44);
  assert.equal(createHash('sha256').update(new Uint8Array(samples.buffer)).digest('hex'),createHash('sha256').update(expected).digest('hex'));
});

test('already cancelled work never creates a worker',async()=>{
  const controller=new AbortController();controller.abort();let starts=0;
  await assert.rejects(prepareChristmasPcm16({signal:controller.signal,createWorker:()=>{starts++;}}),{name:'AbortError'});
  assert.equal(starts,0);
});

test('cancellation and malformed/failed replies terminate exactly once',async()=>{
  for(const mode of ['abort','malformed','error','timeout']){
    const controller=new AbortController();let terminated=0,worker,expire;
    const pending=prepareChristmasPcm16({signal:controller.signal,clock:{later:fn=>{expire=fn;return 1;},cancel:()=>{}},
      createWorker:()=>worker={postMessage(){},terminate(){terminated++;}}});
    if(mode==='abort')controller.abort();
    else if(mode==='malformed')worker.onmessage({data:{kind:'christmas-pcm-v1',rate:48000,buffer:new ArrayBuffer(2)}});
    else if(mode==='error')worker.onerror({message:'untrusted content'});
    else expire();
    await assert.rejects(pending);assert.equal(terminated,1);
    assert.equal(worker.onmessage,null);assert.equal(worker.onerror,null);
  }
});

test('runtime requires prepared PCM; preparation failure creates no audio context',async()=>{
  assert.throws(()=>makeSeasonalSoundtrack(),/off the main thread/);
  let contexts=0;
  await assert.rejects(prepareSeasonalSoundtrack({createContext:()=>{contexts++;},createWorker:()=>{throw new Error('workers unavailable');}}),/workers unavailable/);
  assert.equal(contexts,0);
});
