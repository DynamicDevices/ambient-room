// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
const endpoint='https://api.thingspeak.com/channels/1417/fields/2/last.json';

export function parseCheerLights(value) {
  if(!value || typeof value!=='object' || typeof value.field2!=='string' || !/^#[0-9a-f]{6}$/i.test(value.field2)
    || !Number.isInteger(value.entry_id) || value.entry_id<1
    || typeof value.created_at!=='string' || !Number.isFinite(Date.parse(value.created_at))) {
    throw new TypeError('Invalid CheerLights colour');
  }
  return {color:value.field2.toLowerCase(),sourceUpdatedAt:value.created_at};
}

// Demand-driven, shared cache. No background job, arbitrary URL or credentials.
export function makeCheerLightsFeed({fetcher=fetch,now=Date.now}={}) {
  let latest=null,lastAttempt=-Infinity,inFlight=null;
  const result=()=>({schema:1,color:latest?.color??null,
    status:latest && now()-latest.observedAt<=90000?'fresh':latest?'stale':'unknown',
    observedAt:latest?new Date(latest.observedAt).toISOString():null,
    sourceUpdatedAt:latest?.sourceUpdatedAt??null});
  async function refresh() {
    lastAttempt=now();
    try {
      const response=await fetcher(endpoint,{redirect:'error',signal:AbortSignal.timeout(5000),headers:{Accept:'application/json'}});
      if(!response.ok) throw new Error('CheerLights unavailable');
      // Bound the bytes before parsing, including chunked responses.
      if(!response.body) throw new Error('No CheerLights response');
      const reader=response.body.getReader(),chunks=[];let size=0;
      try {
        for(;;){const {done,value}=await reader.read();if(done)break;
          size+=value.length;if(size>2048)throw new Error('CheerLights response too large');chunks.push(value);}
      } finally {await reader.cancel();reader.releaseLock();}
      const parsed=parseCheerLights(JSON.parse(Buffer.concat(chunks).toString('utf8')));
      latest={...parsed,observedAt:now()};
    } catch { /* Last known colour ages honestly; a quiet strip is preferable. */ }
  }
  return async()=>{
    if(inFlight)await inFlight;
    else if(now()-lastAttempt>=20000){inFlight=refresh();try{await inFlight;}finally{inFlight=null;}}
    return result();
  };
}
