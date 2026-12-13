import test from 'node:test';
import assert from 'node:assert/strict';
import {makeHandler} from '../cloudflare/digitaltwins-worker.mjs';
import {makeAuth,cookies,SESSION} from '../cloudflare/digitaltwins-auth.mjs';
import {env as authEnv} from './digitaltwins-fixtures.mjs';
const origin='https://digitaltwins.briar.codes';
const now=Date.now();
const env={...authEnv,DIGITALTWINS_STOP_AT:new Date(now+60000).toISOString(),
  ASSETS:{fetch:async()=>new Response('room')}};
const identity={user:{sub:'google-oauth2|viewer',email_verified:true,email:'viewer@example.invalid'},expiresAt:now+30000,
  policy:{'ambient-room':{visibility:'private',subjects:[],emails:['viewer@example.invalid']}}};

test('new ambient entrypoint requires explicit stop time and room authorization',async()=>{
  const handler=makeHandler({authenticate:async()=>identity,now:()=>now});
  assert.equal((await handler(new Request(origin+'/'),env)).status,200);
  assert.equal((await handler(new Request(origin+'/'),{...env,DIGITALTWINS_STOP_AT:''})).status,503);
  assert.equal((await handler(new Request(origin+'/'),{...env,DIGITALTWINS_STOP_AT:new Date(now-1).toISOString()})).status,503);
  const anonymous=makeHandler({authenticate:async()=>({policy:{}}),now:()=>now});
  for(const path of ['/','/source.tar.gz','/room3d.bundle.js','/api/cheerlights','/api/live/room']) {
    assert.equal((await anonymous(new Request(origin+path),env)).status,401);
  }
  const uninvited=makeHandler({authenticate:async()=>({...identity,policy:{}}),now:()=>now});
  assert.equal((await uninvited(new Request(origin+'/'),env)).status,403);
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
  assert.equal((await expired(new Request(origin+'/'),env)).status,401);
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
 assert.equal((await expired(new Request(origin+'/'),settings)).status,401);
 const anonymous=makeHandler({authenticate:async()=>({policy:{}}),now:()=>now});
 assert.equal((await anonymous(new Request(origin+'/'),settings)).status,401);
 assert.equal((await handler(new Request(origin+'/'),{...settings,DIGITALTWINS_STOP_AT:env.DIGITALTWINS_STOP_AT})).status,503);
 assert.equal((await handler(new Request(origin+'/'),{...settings,DIGITALTWINS_LIFETIME:'unknown'})).status,503);
 assert.equal((await handler(new Request(origin+'/state',{method:'POST',body:'{}'}),{...settings,LAMP_PUBLISH_KEY:'ab'.repeat(32)})).status,401);
});

test('HEAD denials and authentication responses never include response bodies',async()=>{
 const anonymous=makeHandler({now:()=>now});
 for(const path of ['/','/source.tar.gz','/auth/account','/auth/session']) {
  const response=await anonymous(new Request(origin+path,{method:'HEAD'}),env);
  assert.ok(response.status>=400);assert.equal(await response.text(),'');
 }
 const denied=makeHandler({authenticate:async()=>({...identity,policy:{}}),now:()=>now});
 const response=await denied(new Request(origin+'/',{method:'HEAD'}),env);
 assert.ok(response.status>=400);assert.equal(await response.text(),'');
});
