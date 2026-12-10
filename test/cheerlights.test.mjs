// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {makeCheerLightsFeed,parseCheerLights} from '../cheerlights.mjs';
import * as THREE from 'three';
import {followCheerLights} from '../public/room-cheerlights.js';

const message={field2:'#800080',entry_id:1234,created_at:'2026-01-01T12:00:00Z'};
test('CheerLights accepts only a hex colour and source observation',()=>{
  assert.equal(parseCheerLights(message).color,'#800080');
  for(const field2 of ['red','url(http://example.invalid)','<script>','#fff',null,['#ffffff']])
    assert.throws(()=>parseCheerLights({...message,field2}));
});
test('CheerLights caches, coalesces requests and distinguishes source age from fetch age',async()=>{
  let clock=1800000000000,calls=0;
  const feed=makeCheerLightsFeed({now:()=>clock,fetcher:async(url,options)=>{
    calls++;assert.equal(url,'https://api.thingspeak.com/channels/1417/fields/2/last.json');
    assert.equal(options.redirect,'error');return Response.json(message);
  }});
  const [a,b]=await Promise.all([feed(),feed()]);
  assert.equal(calls,1);assert.deepEqual(a,b);assert.equal(a.status,'fresh');
  // A global colour can be unchanged for hours and still be the current colour.
  assert.equal(a.sourceUpdatedAt,message.created_at);
  await feed();assert.equal(calls,1);clock+=20001;await feed();assert.equal(calls,2);
});
test('CheerLights fails quiet, bounds responses and expires the last successful observation',async()=>{
  let clock=1800000000000,mode='ok';
  const feed=makeCheerLightsFeed({now:()=>clock,fetcher:async()=>{
    if(mode==='fail')throw new Error('offline');
    return mode==='large'?new Response('x'.repeat(2049)):Response.json(message);
  }});
  assert.equal((await feed()).status,'fresh');
  clock+=20001;mode='large';assert.equal((await feed()).color,'#800080');
  clock+=91000;mode='fail';assert.equal((await feed()).status,'stale');
  const offline=makeCheerLightsFeed({fetcher:async()=>{throw new Error('offline');}});
  assert.deepEqual(await offline(),{schema:1,color:null,status:'unknown',observedAt:null,sourceUpdatedAt:null});
});
test('shelf follows a fresh colour, goes dark when stale and stops cleanly',async()=>{
  const strip={material:new THREE.MeshStandardMaterial({emissive:'#ffffff'}),light:new THREE.PointLight()};
  const tick=()=>new Promise(resolve=>setImmediate(resolve));
  const fetcher=async()=>Response.json({schema:1,color:'#800080',status:'fresh',observedAt:new Date().toISOString()});
  const stop=followCheerLights(strip,{fetcher});
  try{
    await tick();assert.equal(strip.material.emissive.getHexString(),'800080');
    assert.ok(strip.light.intensity>0);
  }finally{stop();}
  assert.equal(strip.light.intensity,0);
  const stopStale=followCheerLights(strip,{fetcher:async()=>Response.json({schema:1,color:'#800080',status:'stale',observedAt:'2026-01-01T00:00:00Z'})});
  try{await tick();assert.equal(strip.light.intensity,0);}finally{stopStale();strip.material.dispose();}
});
