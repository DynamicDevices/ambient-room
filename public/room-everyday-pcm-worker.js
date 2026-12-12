// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {everydayTrack,decodeEverydayPcm} from './room-everyday-pcm.js';

let started=false;
self.onmessage=async event=>{
  if(started||event.data?.kind!=='prepare-everyday-pcm-v1')throw new Error('Invalid everyday preparation request');
  started=true;
  try{
    const response=await fetch(new URL('./after-the-workbench.wav',import.meta.url),{credentials:'same-origin',redirect:'error'});
    if(!response.ok||!response.body)throw new Error('Everyday recording unavailable');
    const reader=response.body.getReader(),bytes=new Uint8Array(everydayTrack.bytes);
    let offset=0;
    try{
      while(true){
        const {done,value}=await reader.read();if(done)break;
        if(offset+value.length>bytes.length)throw new Error('Everyday recording exceeds exact size');
        bytes.set(value,offset);offset+=value.length;
      }
    }finally{await reader.cancel();reader.releaseLock();}
    if(offset!==bytes.length)throw new Error('Incomplete everyday recording');
    const samples=await decodeEverydayPcm(bytes.buffer);
    self.postMessage({kind:'everyday-pcm-v1',rate:everydayTrack.rate,buffer:samples.buffer},[samples.buffer]);
  }catch{self.postMessage({kind:'everyday-pcm-error'});}
};
