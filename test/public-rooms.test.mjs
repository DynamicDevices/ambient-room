// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. Synthetic identities only; no provider/network or live data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {makeHandler} from '../cloudflare/digitaltwins-worker.mjs';
import {ROOM_VISIBILITY,roomVisibility} from '../cloudflare/room-visibility.mjs';
import {PUBLIC_WATCH_SCRIPT,PUBLIC_WATCH_HASH} from '../cloudflare/site-session-ui.mjs';
const origin='https://sandbox.briar.codes';
const now=Date.now();
const room='<html><head><meta name="ambient-live" content="room"></head><body><header>Room</header><canvas></canvas><footer>PRIVATE PREVIEW · NO HOME CONTROL · LIVE OBSERVATION · READ ONLY · Read-only room observations. Missing sources remain unknown. · Reported room state is observed read-only. Modes follow manual HA helpers. Nothing in your home is controlled.<div data-briar-room-session>old</div></footer></body></html>';
const assets=[];
const env={DIGITALTWINS_LIFETIME:'ongoing',ASSETS:{fetch:async r=>{
  assets.push(r);
  const html=new URL(r.url).pathname==='/room3d.html';
  return new Response(r.method==='HEAD'?null:html?room:'asset',{headers:{'Content-Type':html?'text/html':'text/plain',ETag:'before'}});
}}};
test('all current rooms are explicitly public; unknown or malformed visibility fails closed',()=>{
  assert.deepEqual(Object.values(ROOM_VISIBILITY),['public','public','public']);
  for(const name of ['unknown','constructor','__proto__'])assert.equal(roomVisibility(name),null);
  assert.equal(roomVisibility('ambient-room',{}),null);
  for(const visibility of [null,false,1,'public'])assert.equal(roomVisibility('ambient-room',visibility),null);
  assert.equal(roomVisibility('ambient-room',{'ambient-room':'registered'}),null);
});
test('anonymous room entry and exact rendering assets work without any authentication',async()=>{
  const handler=makeHandler({now:()=>now,authenticate:async()=>{throw Error('Must not authenticate guest rendering');}});
  for(const path of ['/rooms/alex/','/room3d.bundle.js','/room3d.css','/room-everyday-pcm.js','/after-the-workbench.wav','/LICENSE','/ATTRIBUTION.md','/source.tar.gz']){
    for(const method of ['GET','HEAD']){
      const response=await handler(new Request(origin+path,{method,headers:{Cookie:'unrelated=synthetic'}}),env);
      assert.equal(response.status,200,path);assert.equal(response.headers.get('Location'),null);
      if(method==='HEAD')assert.equal(await response.text(),'');
    }
  }
  for(const r of assets){assert.equal([...r.headers].length,0);assert.equal(new URL(r.url).search,'');}
});
test('public room uses labelled demo state and no private watcher; optional controls reflect session',async()=>{
  for(const [auth,signedIn] of [[{},false],[{response:new Response('invalid',{status:401})},false],[{user:{sub:'synthetic',email_verified:false}},true],[{user:{sub:'synthetic',email_verified:true}},true]]){
    const handler=makeHandler({now:()=>now,authenticate:async()=>auth});
    const response=await handler(new Request(origin+'/rooms/alex/',{headers:{Cookie:'__Host-dt_session=synthetic'}}),env);
    assert.equal(response.status,200);const html=await response.text();
    assert.match(html,/ambient-live" content="demo/);assert.match(html,/Demo household state, not live home data/);
    assert.match(html,/PUBLIC ROOM · DEMO HOUSEHOLD STATE/);
    assert.doesNotMatch(html,/PRIVATE PREVIEW|LIVE OBSERVATION|Reported room state is observed/);
    assert.doesNotMatch(html,/ambient-live" content="room|location.replace\('\/\?signedout=1'\)/);
    assert.equal(html.includes('>Sign out</button>'),signedIn);
    assert.equal(html.includes('>Sign in</a>'),!signedIn);
    assert.doesNotMatch(html,/synthetic|email_verified/);
    if(signedIn)assert.ok(response.headers.get('Content-Security-Policy').includes(PUBLIC_WATCH_HASH));
  }
  const handler=makeHandler({now:()=>now,authenticate:async()=>{throw Error('Expired session');}});
  assert.equal((await handler(new Request(origin+'/rooms/alex/',{headers:{Cookie:'__Host-dt_session=invalid'}}),env)).status,200);
});
test('private visibility preserves live metadata and private wording; builder leaves the decision to runtime',async()=>{
  const authenticate=async()=>({user:{sub:'synthetic',email:'viewer@example.invalid',email_verified:true},expiresAt:now+60_000,policy:{'ambient-room':{visibility:'private',subjects:[],emails:['viewer@example.invalid']}}});
  const handler=makeHandler({now:()=>now,authenticate,visibility:{...ROOM_VISIBILITY,'ambient-room':'private'}});
  const response=await handler(new Request(origin+'/rooms/alex/'),env);
  assert.equal(response.status,200);const body=await response.text();
  assert.match(body,/ambient-live" content="room/);
  assert.match(body,/PRIVATE PREVIEW · NO HOME CONTROL/);
  assert.match(body,/LIVE OBSERVATION · READ ONLY/);
  assert.doesNotMatch(body,/PUBLIC ROOM|DEMO HOUSEHOLD STATE|content="demo"/);
  const builder=await readFile(new URL('../scripts/build-cloudflare-preview.mjs',import.meta.url),'utf8');
  assert.doesNotMatch(builder,/content="demo"|PUBLIC ROOM · DEMO HOUSEHOLD STATE/);
  assert.match(builder,/Ambient Room build\./);
});
test('both real household feed endpoints retain verified invitation checks independently of public visibility',async()=>{
  for(const auth of [{policy:{}},{user:{sub:'synthetic',email_verified:false},policy:{}},{user:{sub:'synthetic',email_verified:true},policy:{}}]){
    const handler=makeHandler({now:()=>now,authenticate:async()=>auth});
    for(const path of ['/api/live/tall','/api/live/room']){
      const before=assets.length;
      const response=await handler(new Request(origin+path,{headers:{Upgrade:'websocket',Origin:origin}}),env);
      assert.equal(response.status,auth.user?403:401);assert.equal(assets.length,before);
    }
  }
});
test('unknown paths, arbitrary assets, other origins and writes do not become public',async()=>{
  const handler=makeHandler({now:()=>now,authenticate:async()=>({policy:{}})});
  for(const path of ['/rooms/unknown/','/api/private','/private-photo.jpg','/sandbox.css%2f..%2fprivate','/polycam/alsoldroom/']){
    assert.equal((await handler(new Request(origin+path),env)).status,404,path);
  }
  assert.equal((await handler(new Request('https://elsewhere.invalid/rooms/alex/'),env)).status,404);
  assert.equal((await handler(new Request(origin+'/rooms/alex/',{method:'POST'}),env)).status,405);
  assert.equal((await handler(new Request(origin+'/state',{method:'POST',body:'{}'}),{...env,LAMP_PUBLISH_KEY:'ab'.repeat(32)})).status,401);
});
test('public room asset redirects cannot substitute an unexpected document',async()=>{
  const handler=makeHandler({now:()=>now});
  const redirected=new Response('unexpected');Object.defineProperty(redirected,'redirected',{value:true});
  for(const response of [new Response(null,{status:302,headers:{Location:'/private'}}),redirected]){
    const settings={...env,ASSETS:{fetch:async r=>{assert.equal(r.redirect,'manual');return response;}}};
    const r=await handler(new Request(origin+'/rooms/alex/'),settings);
    assert.equal(r.status,503);assert.equal(r.headers.get('Location'),null);assert.doesNotMatch(await r.text(),/unexpected/);
  }
});
test('directory labels follow the same visibility contract and public links avoid login',async()=>{
  const html=await readFile(new URL('../public/sandbox.html',import.meta.url),'utf8');
  const settings={...env,ASSETS:{fetch:async()=>new Response(html)}};
  const handler=makeHandler({now:()=>now,authenticate:async()=>({})});
  const response=await handler(new Request(origin+'/?experiment=ambient-room'),settings);
  const body=await response.text();
  assert.equal((body.match(/data-room-access="[a-z-]+">Public · no account needed\./g)||[]).length,3);
  assert.doesNotMatch(body,/Sign in to enter this private experiment/);
  for(const path of ['/rooms/alex/','/polycam/alsoldroom/','/polycam/alsnewroom/'])assert.ok(body.includes('href="'+path+'"'));
  const privateHandler=makeHandler({now:()=>now,visibility:{...ROOM_VISIBILITY,'ambient-room':'private'},authenticate:async()=>({policy:{}})});
  assert.equal((await privateHandler(new Request(origin+'/rooms/alex/'),env)).status,401);
  const privateBody=await (await privateHandler(new Request(origin+'/'),settings)).text();
  assert.match(privateBody,/data-room-access="ambient-room">Private/);
});
test('public session watcher refreshes the current room rather than taking visitors back to the directory',async()=>{
  let reloads=0,receive;const events={};
  vm.runInNewContext(PUBLIC_WATCH_SCRIPT,{location:{origin,reload:()=>reloads++},BroadcastChannel:class{addEventListener(_,fn){receive=fn;}},document:{visibilityState:'visible',addEventListener:(name,fn)=>events[name]=fn},addEventListener:(name,fn)=>events[name]=fn,fetch:async()=>({ok:true,json:async()=>({authenticated:false})})});
  receive({data:{type:'signed-out'}});assert.equal(reloads,1);
  await events.focus();assert.equal(reloads,2);
});
