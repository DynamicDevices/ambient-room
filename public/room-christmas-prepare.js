// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {christmasSampleRate} from './room-christmas-pcm.js';
import {loopSeconds} from './room-christmas-score.js';

// Render the fixed original score off the scene's main thread. A preparation
// watchdog is a finite application timeout, not an agent polling loop.
export function prepareChristmasPcm16({signal,createWorker,clock}={}) {
  createWorker??=()=>new Worker(new URL('./room-christmas-pcm-worker.js',import.meta.url),{type:'module'});
  clock??={later:(fn,delay)=>globalThis.setTimeout(fn,delay),cancel:id=>globalThis.clearTimeout(id)};
  return new Promise((resolve,reject)=>{
    let worker,timer,finished=false;
    const abort=()=>finish(new DOMException('Seasonal preparation cancelled','AbortError'));
    function finish(error,samples){
      if(finished)return;
      finished=true;clock.cancel(timer);signal?.removeEventListener('abort',abort);
      if(worker){worker.onmessage=worker.onerror=null;worker.terminate();}
      if(error)reject(error);else resolve(samples);
    }
    if(signal?.aborted){abort();return;}
    try{
      worker=createWorker();
      worker.onmessage=event=>{
        const value=event.data;
        if(!value||Object.keys(value).sort().join(',')!=='buffer,kind,rate'||value.kind!=='christmas-pcm-v1'
          ||value.rate!==christmasSampleRate||!(value.buffer instanceof ArrayBuffer)
          ||value.buffer.byteLength!==Math.round(loopSeconds*christmasSampleRate)*2){
          finish(new Error('Invalid seasonal worker reply'));return;
        }
        finish(null,new Int16Array(value.buffer));
      };
      worker.onerror=()=>finish(new Error('Seasonal worker failed'));
      signal?.addEventListener('abort',abort,{once:true});
      // Measured fixed score generation is about one second here; allow startup
      // headroom but never leave a failed/stuck worker attached indefinitely.
      timer=clock.later(()=>finish(new Error('Seasonal preparation timed out')),10000);
      if(signal?.aborted){abort();return;}
      worker.postMessage({kind:'render-christmas-pcm-v1'});
    }catch(error){finish(error);}
  });
}
