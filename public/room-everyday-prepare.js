// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {everydayTrack} from './room-everyday-pcm.js';

export function prepareEverydayPcm16({signal,createWorker,clock}={}){
  createWorker??=()=>new Worker(new URL('./room-everyday-pcm-worker.js',import.meta.url),{type:'module'});
  clock??={later:(fn,delay)=>globalThis.setTimeout(fn,delay),cancel:id=>globalThis.clearTimeout(id)};
  return new Promise((resolve,reject)=>{
    let worker,timer,finished=false;
    const abort=()=>finish(new DOMException('Everyday preparation cancelled','AbortError'));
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
        if(!value||Object.keys(value).sort().join(',')!=='buffer,kind,rate'||value.kind!=='everyday-pcm-v1'
          ||value.rate!==everydayTrack.rate||!(value.buffer instanceof ArrayBuffer)
          ||value.buffer.byteLength!==everydayTrack.frames*everydayTrack.channels*2){
          finish(new Error('Invalid everyday worker reply'));return;
        }
        finish(null,new Int16Array(value.buffer));
      };
      worker.onerror=()=>finish(new Error('Everyday worker failed'));
      signal?.addEventListener('abort',abort,{once:true});
      timer=clock.later(()=>finish(new Error('Everyday preparation timed out')),15000);
      if(signal?.aborted){abort();return;}
      worker.postMessage({kind:'prepare-everyday-pcm-v1'});
    }catch(error){finish(error);}
  });
}
