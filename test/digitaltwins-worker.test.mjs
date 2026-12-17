import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {makeHandler as workerHandler} from '../cloudflare/digitaltwins-worker.mjs';
// Retain the original denial suite for explicitly designated private rooms.
const makeHandler = (options={}) => workerHandler({visibility:{'ambient-room':'private',alsoldroom:'private',alsnewroom:'private'},...options});
import {makeHandler as legacyHandler} from '../cloudflare/worker.mjs';
import {makeAuth,cookies,SESSION} from '../cloudflare/digitaltwins-auth.mjs';
import {env as authEnv} from './digitaltwins-fixtures.mjs';
const origin='https://sandbox.briar.codes';
const now=Date.now();
const env={...authEnv,DIGITALTWINS_STOP_AT:new Date(now+60000).toISOString(),
  ASSETS:{fetch:async()=>new Response('room')}};
const identity={user:{sub:'google-oauth2|viewer',email_verified:true,email:'viewer@example.invalid'},expiresAt:now+30000,
  policy:{'ambient-room':{visibility:'private',subjects:[],emails:['viewer@example.invalid']}}};

test('public directory and private room use distinct fixed assets',async()=>{
 const calls=[];
 const settings={...env,ASSETS:{fetch:async request=>{calls.push(new URL(request.url).pathname);return new Response('asset');}}};
 const invited=makeHandler({authenticate:async()=>identity,now:()=>now});
 const paths=new Map([['/','/sandbox.html'],['/index.html','/sandbox.html'],['/rooms/alex/','/room3d.html'],['/sandbox.css','/sandbox.css']]);
 for(const [path,asset]of paths){
  assert.equal((await invited(new Request(origin+path),settings)).status,200);
  assert.equal(calls.at(-1),asset);
  const head=await invited(new Request(origin+path,{method:'HEAD'}),settings);
  assert.equal(head.status,200);assert.equal(await head.text(),'');
 }
 for(const [auth,status]of [[{policy:{}},401],[{...identity,policy:{}},403]]){
  const denied=makeHandler({authenticate:async()=>auth,now:()=>now});
  const before=calls.length;
  assert.equal((await denied(new Request(origin+'/rooms/alex/'),settings)).status,status);
  assert.equal(calls.length,before);
  for(const path of ['/','/index.html','/sandbox.css'])assert.equal((await denied(new Request(origin+path),settings)).status,200);
 }
 assert.equal((await invited(new Request('https://digitaltwins.briar.codes/'),settings)).status,404);
 const legacy=legacyHandler({now:()=>now,stopAt:now+60000,viewerSession:async()=>({expiresAt:now+30000})});
 assert.equal((await legacy(new Request('https://ambient.dynamicdevices.co.uk/'),settings)).status,200);
 assert.equal(calls.at(-1),'/room3d.html');
 assert.equal((await legacy(new Request('https://ambient.dynamicdevices.co.uk/rooms/alex/'),settings)).status,404);
});

test('directory links real experiments, separate avatar access and visible source/credit',async()=>{
 const html=await readFile(new URL('../public/sandbox.html',import.meta.url),'utf8');
 for(const target of ['/rooms/alex/','/polycam/alsoldroom/','/polycam/alsnewroom/','https://briar.codes/avatar/','https://briar.codes/avatar/gym/','/auth/login?returnTo=%2F','https://github.com/DynamicDevices/ambient-room','https://github.com/DynamicDevices/ambient-room/blob/main/LICENSE','https://github.com/DynamicDevices/ambient-room/blob/main/ATTRIBUTION.md','https://github.com/DynamicDevices/ambient-room/blob/main/public/THIRD_PARTY_NOTICES.txt'])assert.ok(html.includes('href="'+target+'"'));
 for(const label of ['Digital Sandbox','Hans Scharler','CheerLights Live / Dial-Up Dusk','approximate model','Avatar access is separate'])assert.ok(html.includes(label));
 assert.doesNotMatch(html,/<iframe|<script|https?:\/\/[^" ]*polycam/i);
});

test('new ambient entrypoint requires explicit stop time and room authorization',async()=>{
  const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
  assert.equal((await handler(new Request(origin+'/'),env)).status,200);
  assert.equal((await handler(new Request(origin+'/'),{...env,DIGITALTWINS_STOP_AT:''})).status,503);
  assert.equal((await handler(new Request(origin+'/'),{...env,DIGITALTWINS_STOP_AT:new Date(now-1).toISOString()})).status,503);
  const anonymous=makeHandler({authenticate:async()=>({policy:{}}),now:()=>now});
  for(const path of ['/rooms/alex/','/source.tar.gz','/room3d.bundle.js','/api/cheerlights','/api/live/room']) {
    assert.equal((await anonymous(new Request(origin+path),env)).status,401);
  }
  const uninvited=makeHandler({authenticate:async()=>({...identity,policy:{}}),now:()=>now});
  assert.equal((await uninvited(new Request(origin+'/rooms/alex/'),env)).status,403);
});

test('publisher stays machine-authenticated and cannot use human session as authority',async()=>{
  const handler=makeHandler({authenticate:async()=>{throw Error('Publisher must not use human login');},now:()=>now});
  const response=await handler(new Request(origin+'/state',{method:'POST',body:'{}'}),{...env,LAMP_PUBLISH_KEY:'ab'.repeat(32)});
  assert.equal(response.status,401);
  assert.equal((await handler(new Request('https://ambient-feed.dynamicdevices.co.uk/state',{method:'POST',body:'{}'}),env)).status,404);
});

test('live viewer requires the new origin and an unexpired session',async()=>{
  const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
  const response=await handler(new Request(origin+'/api/live/room',{headers:{Upgrade:'websocket',Origin:'https://ambient.dynamicdevices.co.uk'}}),env);
  assert.equal(response.status,403);
  const expired=makeHandler({authenticate:async()=>({...identity,expiresAt:now-1}),now:()=>now});
  assert.equal((await expired(new Request(origin+'/rooms/alex/'),env)).status,401);
});

test('ambient entrypoint dispatches same-origin logout before its read-only asset gate',async()=>{
  let loggedOut=false;
  const authenticate=makeAuth({clientFactory:()=>({stateStore:{get:async()=>undefined},client:{
    logout:async(options,context)=>{loggedOut=true;cookies.deleteCookie(SESSION,context);return new URL('https://briar.uk.auth0.com/logout');},
  }})});
  const handler=makeHandler({authenticate,now:()=>now});
  const response=await handler(new Request(origin+'/auth/logout',{method:'POST',headers:{Origin:origin}}),{...env,BRIAR_LOGOUT_SECRET:'cd'.repeat(32)});
  assert.equal(response.status,303);assert.equal(loggedOut,false);
  assert.match(response.headers.get('Set-Cookie'),/__Host-briar_logout_intent=/);
  loggedOut=false;
  assert.equal((await handler(new Request(origin+'/auth/logout',{method:'POST',headers:{Origin:'https://example.invalid'}}),{...env,BRIAR_LOGOUT_SECRET:'cd'.repeat(32)})).status,403);
  assert.equal(loggedOut,false);
});

test('explicit ongoing private service retains session expiry and publisher authentication',async()=>{
 const settings={...env,DIGITALTWINS_LIFETIME:'ongoing'};delete settings.DIGITALTWINS_STOP_AT;
 const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
 assert.equal((await handler(new Request(origin+'/'),settings)).status,200);
 const expired=makeHandler({authenticate:async()=>({...identity,expiresAt:now-1}),now:()=>now});
 assert.equal((await expired(new Request(origin+'/rooms/alex/'),settings)).status,401);
 const anonymous=makeHandler({authenticate:async()=>({policy:{}}),now:()=>now});
 assert.equal((await anonymous(new Request(origin+'/rooms/alex/'),settings)).status,401);
 assert.equal((await handler(new Request(origin+'/'),{...settings,DIGITALTWINS_STOP_AT:env.DIGITALTWINS_STOP_AT})).status,503);
 assert.equal((await handler(new Request(origin+'/'),{...settings,DIGITALTWINS_LIFETIME:'unknown'})).status,503);
 assert.equal((await handler(new Request(origin+'/state',{method:'POST',body:'{}'}),{...settings,LAMP_PUBLISH_KEY:'ab'.repeat(32)})).status,401);
});

test('HEAD denials and authentication responses never include response bodies',async()=>{
 const anonymous=makeHandler({now:()=>now});
 for(const path of ['/rooms/alex/','/source.tar.gz','/auth/account','/auth/session']) {
  const response=await anonymous(new Request(origin+path,{method:'HEAD'}),env);
  assert.equal(response.status,path==='/auth/account'?303:path==='/auth/session'?200:401);assert.equal(await response.text(),'');
 }
 const denied=makeHandler({authenticate:async()=>({...identity,policy:{}}),now:()=>now});
 const response=await denied(new Request(origin+'/rooms/alex/',{method:'HEAD'}),env);
 assert.ok(response.status>=400);assert.equal(await response.text(),'');
});

test('new-host sockets expire within a minute and reconnect checks updated invitations',async()=>{
 let current={...identity,expiresAt:now+3600000},expires;
 const handler=makeHandler({authenticate:async()=>current,now:()=>now});
 const settings={...env,DIGITALTWINS_LIFETIME:'ongoing',TALL_LAMP:{idFromName:()=> 'lamp',get:()=>({fetch:async(url,init)=>{expires=Number(init.headers['X-Session-Expires']);return new Response('synthetic socket', {status:200});}})}};
 delete settings.DIGITALTWINS_STOP_AT;
 const request=()=>new Request(origin+'/api/live/room',{headers:{Upgrade:'websocket',Origin:origin}});
 assert.equal((await handler(request(),settings)).status,200);assert.equal(expires,now+60000);
 current={...current,policy:{}};assert.equal((await handler(request(),settings)).status,403);
});
test('authenticated HEAD matches transformed HTML security headers without stale entity metadata',async()=>{
 const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
 const settings={...env,ASSETS:{fetch:async()=>new Response('<html><body>Room</body></html>',{headers:{'Content-Type':'text/html','Content-Length':'36',ETag:'original','Content-Encoding':'identity'}})}};
 const get=await handler(new Request(origin+'/rooms/alex/'),settings);
 const head=await handler(new Request(origin+'/rooms/alex/',{method:'HEAD'}),settings);
 assert.equal(head.status,200);assert.equal(await head.text(),'');
 assert.equal(head.headers.get('Content-Security-Policy'),get.headers.get('Content-Security-Policy'));
 for(const name of ['Content-Length','ETag','Content-Encoding'])assert.equal(head.headers.get(name),null);
});

test('early lifetime failures are bodyless for HEAD',async()=>{
 const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
 for(const settings of [{...env,DIGITALTWINS_LIFETIME:'invalid'},{...env,DIGITALTWINS_STOP_AT:new Date(now-1).toISOString()}]) {
  const response=await handler(new Request(origin+'/auth/session',{method:'HEAD'}),settings);
  assert.equal(response.status,503);assert.equal(await response.text(),'');
 }
});

test('runtime rejects ambiguous or normalized trial cutoffs',async()=>{
 const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
 for(const cutoff of ['2030-01-01','2030-01-01T00:00:00+00:00','2030-02-30T00:00:00Z']) {
  const response=await handler(new Request(origin+'/'),{...env,DIGITALTWINS_STOP_AT:cutoff});
  assert.equal(response.status,503);
 }
});
