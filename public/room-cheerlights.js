// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
export function applyCheerLights(strip,color,intensity){
  const targets=Array.isArray(strip)?strip:[strip];
  const valid=typeof color==='string'&&/^#[0-9a-f]{6}$/i.test(color);
  for(const target of targets){
    for(const material of target.materials??[target.material]){
    if(valid){material.color.set(color);material.emissive.set(color);}
    else{
      // Unknown is an unlit neutral bulb, not the last live colour silently
      // retained in its albedo. Keep offline capture and reconnect deterministic.
      material.color.set('#d9ddd9');material.emissive.set('#000000');
    }
    material.emissiveIntensity=valid?intensity:0;
    }
    target.light.color.set(valid?color:'#000000');
    target.light.intensity=valid?intensity*.35:0;
  }
}
export function followCheerLights(strip,{fetcher=fetch,delay=20000}={}) {
  const targets=Array.isArray(strip)?strip:[strip];
  let stopped=false,timer,request;
  const apply=(color,intensity)=>applyCheerLights(targets,color,intensity);
  apply(null,0);
  async function update(){
    if(stopped)return;
    request=new AbortController();const timeout=setTimeout(()=>request.abort(),6000);
    try{
      const response=await fetcher('/api/cheerlights',{signal:request.signal,cache:'no-store'});
      if(!response.ok)throw new Error('CheerLights unavailable');
      const data=await response.json();
      if(stopped)return;
      if(data.schema!==1 || !['fresh','stale','unknown'].includes(data.status)
        || (data.color!==null && (typeof data.color!=='string' || !/^#[0-9a-f]{6}$/i.test(data.color))))throw new Error('Invalid colour');
      const age=Date.now()-Date.parse(data.observedAt);
      const fresh=data.status==='fresh' && typeof data.color==='string' && Number.isFinite(age) && age>=-5000 && age<=90000;
      apply(fresh?data.color:null,fresh?.8:0);
    }catch{if(!stopped)apply(null,0);}
    finally{clearTimeout(timeout);if(!stopped)timer=setTimeout(update,delay);}
  }
  update();
  return()=>{stopped=true;clearTimeout(timer);request?.abort();apply(null,0);};
}
