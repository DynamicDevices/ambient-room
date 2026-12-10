// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {christmasSampleRate,renderChristmasPcm16} from './room-christmas-pcm.js';
let used=false;
self.onmessage=event=>{
  if(used||event.data?.kind!=='render-christmas-pcm-v1'||Object.keys(event.data).length!==1){
    self.postMessage({kind:'error'});return;
  }
  used=true;
  try{
    const samples=renderChristmasPcm16();
    self.postMessage({kind:'christmas-pcm-v1',rate:christmasSampleRate,buffer:samples.buffer},[samples.buffer]);
  }catch{self.postMessage({kind:'error'});}
};
