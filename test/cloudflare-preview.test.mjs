// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPair,SignJWT} from 'jose';
import {accessSettings,makeHandler,TRIAL_END} from '../cloudflare/worker.mjs';

// Test the protected routes during their authorised trial, independent of the
// day this suite runs. Production keeps its fixed fail-closed deadline. Mock
// Date consistently so JOSE's JWT clock and session-expiry checks agree too.
test.mock.timers.enable({apis:['Date'],now:TRIAL_END-60000});
test.after(()=>test.mock.timers.reset());

const issuer='https://ambient-test.cloudflareaccess.com',audience='a'.repeat(64);
const emails=['owner@example.com','andy@example.com','alex@example.com','dionne@example.com','said@example.com','sixth@example.com','seventh@example.com'];
const {privateKey,publicKey}=await generateKeyPair('RS256');
const alien=await generateKeyPair('RS256');
let reads=0,feeds=0;
const env={ACCESS_ISSUER:issuer,ACCESS_AUD:audience,ACCESS_EMAILS:JSON.stringify(emails),ASSETS:{fetch:async request=>{reads++;return new Response(new URL(request.url).pathname);}}};
const handler=makeHandler({keys:()=>publicKey,feed:async()=>{feeds++;return {status:'unknown',color:null};}});
const token=(claims={},key=privateKey)=>new SignJWT({type:'app',email:emails[0],...claims}).setProtectedHeader({alg:'RS256'}).setSubject('test-user').setIssuer(issuer).setAudience(audience).setIssuedAt().setExpirationTime('1h').sign(key);
const request=(path='/',jwt,extra={})=>new Request('https://ambient.dynamicdevices.co.uk'+path,{...extra,headers:{...(jwt?{'Cf-Access-Jwt-Assertion':jwt}:{}),...extra.headers}});

test('trial deadline blocks viewer and machine traffic before downstream access',async()=>{
  for(const time of [TRIAL_END,TRIAL_END+1]){
    const closed=makeHandler({now:()=>time,keys:()=>{throw new Error('must not inspect JWT');},feed:()=>{throw new Error('must not fetch');}});
    for(const url of ['https://ambient.dynamicdevices.co.uk/','https://ambient.dynamicdevices.co.uk/api/live/tall','https://ambient.dynamicdevices.co.uk/api/live/room','https://ambient-feed.dynamicdevices.co.uk/state']){
      const response=await closed(new Request(url),{});
      assert.equal(response.status,503);assert.equal(await response.text(),'Trial ended');
      assert.equal(response.headers.get('Cache-Control'),'private, no-store');
    }
  }
});

test('socket lifetime never outlives the project trial even with a longer JWT',async()=>{
  const limited=makeHandler({keys:()=>publicKey});
  const jwt=await new SignJWT({type:'app',email:emails[0]}).setProtectedHeader({alg:'RS256'})
    .setSubject('deadline-test').setIssuer(issuer).setAudience(audience).setIssuedAt()
    .setExpirationTime(Math.floor(TRIAL_END/1000)+3600).sign(privateKey);
  let expires;
  const liveEnv={...env,TALL_LAMP:{idFromName:()=> 'tall-lamp',get:()=>({fetch:async(url,options)=>{
    expires=Number(options.headers['X-Session-Expires']);return new Response('fixture',{status:503});
  }})}};
  for(const path of ['/api/live/tall','/api/live/room']){
    assert.equal((await limited(request(path,jwt,{headers:{Upgrade:'websocket',Origin:'https://ambient.dynamicdevices.co.uk'}}),liveEnv)).status,503);
    assert.equal(expires,TRIAL_END);
  }
});

test('all preview routes deny missing or forged Access assertions before reading assets or upstream',async()=>{
  const before=[reads,feeds];
  for(const path of ['/','/explore/','/room3d.bundle.js','/api/live/tall','/api/live/room','/api/cheerlights','/LICENSE','/source.tar.gz','/THIRD_PARTY_NOTICES.txt']){
    assert.equal((await handler(request(path),env)).status,401);
    assert.equal((await handler(request(path,await token({},alien.privateKey)),env)).status,401);
    assert.equal((await handler(request(path,undefined,{headers:{'Cf-Access-Authenticated-User-Email':emails[0]}}),env)).status,401);
  }
  assert.deepEqual([reads,feeds],before);
});

test('seasonal worker modules retain Access, fixed-path and read-only protections',async()=>{
  const jwt=await token(),forged=await token({},alien.privateKey);
  for(const name of ['room-christmas-pcm-worker.js','room-christmas-pcm.js','room-christmas-score.js','room-score.js',
    'room-everyday-pcm-worker.js','room-everyday-pcm.js','after-the-workbench.wav']){
    const path='/'+name,before=reads;
    assert.equal((await handler(request(path),env)).status,401);
    assert.equal((await handler(request(path,forged),env)).status,401);
    assert.equal(reads,before);
    const response=await handler(request(path,jwt),env);
    assert.equal(response.status,200);assert.equal(await response.text(),path);
    assert.equal(response.headers.get('Cache-Control'),'private, no-store');
    assert.equal((await handler(request(path,jwt,{method:'POST'}),env)).status,405);
    assert.equal((await handler(request('/private/'+name,jwt),env)).status,404);
  }
});

test('whole-room viewer route preserves origin, authentication and read-only gates',async()=>{
  let calls=0;
  const liveEnv={...env,TALL_LAMP:{idFromName:name=>{assert.equal(name,'tall-lamp');return name;},get:()=>({fetch:async(url,options)=>{
    calls++;assert.equal(url,'https://lamp/room-view');
    assert.deepEqual(Object.keys(options.headers).sort(),['Upgrade','X-Session-Expires']);
    return new Response('fixture',{status:503});
  }})}};
  const jwt=await token(),headers={Upgrade:'websocket',Origin:'https://ambient.dynamicdevices.co.uk'};
  for(const claims of [{email:'other@example.com'},{type:'service'}])
    assert.equal((await handler(request('/api/live/room',await token(claims),{headers}),liveEnv)).status,403);
  assert.equal((await handler(request('/api/live/room',jwt,{headers:{...headers,Origin:'https://evil.test'}}),liveEnv)).status,403);
  assert.equal((await handler(request('/api/live/room',jwt,{method:'POST'}),liveEnv)).status,405);
  assert.equal((await handler(request('/api/live/room?entity_id=private',jwt,{headers}),liveEnv)).status,400);
  assert.equal(calls,0);
  assert.equal((await handler(request('/api/live/room',jwt,{headers}),liveEnv)).status,503);
  assert.equal(calls,1);
});

test('live socket requires exact origin, verified JWT and unexpired session before fixed object access',async()=>{
  let calls=0;
  const liveEnv={...env,TALL_LAMP:{idFromName:name=>{assert.equal(name,'tall-lamp');return name;},get:()=>({fetch:async(url,options)=>{
    calls++;assert.equal(url,'https://lamp/view');assert.ok(Number(options.headers['X-Session-Expires'])>Date.now());
    assert.deepEqual(Object.keys(options.headers).sort(),['Upgrade','X-Session-Expires']);return new Response('fixture',{status:503});
  }})}};
  const headers={Upgrade:'websocket',Origin:'https://ambient.dynamicdevices.co.uk'};
  for(const claims of [{email:'other@example.com'},{type:'service'}])assert.equal((await handler(request('/api/live/tall',await token(claims),{headers}),liveEnv)).status,403);
  assert.equal((await handler(request('/api/live/tall',await token(),{headers:{...headers,Origin:'https://evil.test'}}),liveEnv)).status,403);
  assert.equal(calls,0);
  assert.equal((await handler(request('/api/live/tall',await token(),{headers}),liveEnv)).status,503);assert.equal(calls,1);
});

test('signed sessions are bound to this Access app, issuer, expiry, type and exact email',async()=>{
  for(const email of emails)assert.equal((await handler(request('/',await token({email})),env)).status,200);
  assert.equal((await handler(request('/',await token({email:'other@example.com'})),env)).status,403);
  assert.equal((await handler(request('/',await token({email:'owner@example.com.attacker.test'})),env)).status,403);
  assert.equal((await handler(request('/',await token({type:'service'})),env)).status,403);
  const wrongAudience=await new SignJWT({email:emails[0],type:'app'}).setProtectedHeader({alg:'RS256'}).setSubject('user').setIssuer(issuer).setAudience('b'.repeat(64)).setIssuedAt().setExpirationTime('1h').sign(privateKey);
  assert.equal((await handler(request('/',wrongAudience),env)).status,401);
  const expired=await new SignJWT({email:emails[0],type:'app'}).setProtectedHeader({alg:'RS256'}).setSubject('user').setIssuer(issuer).setAudience(audience).setIssuedAt(1).setExpirationTime(2).sign(privateKey);
  assert.equal((await handler(request('/',expired),env)).status,401);
  const wrongIssuer=await new SignJWT({email:emails[0],type:'app'}).setProtectedHeader({alg:'RS256'}).setSubject('user').setIssuer('https://other.cloudflareaccess.com').setAudience(audience).setIssuedAt().setExpirationTime('1h').sign(privateKey);
  assert.equal((await handler(request('/',wrongIssuer),env)).status,401);
});

test('configuration fails closed and cannot widen to domains or empty email lists',async()=>{
  for(const invalid of [{ACCESS_AUD:''},{ACCESS_ISSUER:'https://attacker.test'},{ACCESS_EMAILS:'[]'},
    {ACCESS_EMAILS:JSON.stringify(emails.slice(0,6))},
    {ACCESS_EMAILS:JSON.stringify([...emails,'eighth@example.com'])},
    {ACCESS_EMAILS:JSON.stringify([...emails.slice(0,6),emails[0]])},
    {ACCESS_EMAILS:JSON.stringify([...emails.slice(0,6),'*@example.com'])}]){
    assert.throws(()=>accessSettings({...env,...invalid}));
    assert.equal((await handler(request('/',await token()),{...env,...invalid})).status,503);
  }
});

test('authenticated preview is read-only, no-store, exact-path only, with no alternate hostname',async()=>{
  const jwt=await token();
  const view=await handler(request('/explore/?panda=present',jwt),env);
  assert.equal(view.status,200);assert.equal(await view.text(),'/room3d.html');
  assert.equal(view.headers.get('Cache-Control'),'private, no-store');
  assert.ok(view.headers.get('Content-Security-Policy').includes("frame-ancestors 'none'"));
  for(const path of ['/api/command','/.env','/photos/private-reference.jpeg','/server.mjs','/api/ha'])assert.equal((await handler(request(path,jwt),env)).status,404);
  assert.equal((await handler(request('/',jwt,{method:'POST'}),env)).status,405);
  assert.equal((await handler(new Request('https://ambient-room-preview.example.workers.dev/',{headers:{'Cf-Access-Jwt-Assertion':jwt}}),env)).status,404);
  const head=await handler(request('/',jwt,{method:'HEAD'}),env);assert.equal(head.status,200);assert.equal(await head.text(),'');
  const feed=await handler(request('/api/cheerlights',jwt),env);assert.deepEqual(await feed.json(),{status:'unknown',color:null});
});

test('the seventh configured viewer can read the preview',async()=>{const res=await handler(request('/',await token({email:emails[6]})),env);assert.equal(res.status,200);});
