import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {makeHandler as workerHandler} from '../cloudflare/digitaltwins-worker.mjs';
// This suite preserves the directory/private-room separation for private rooms.
const makeHandler = (options={}) => workerHandler({visibility:{'ambient-room':'private',alsoldroom:'private',alsnewroom:'private'},...options});
const origin='https://sandbox.briar.codes';
const now=Date.now();
const settings={DIGITALTWINS_LIFETIME:'ongoing'};

test('only the exact public assets bypass authentication; inbound identity never reaches ASSETS',async()=>{
 const calls=[];
 const handler=makeHandler({now:()=>now,authenticate:async()=>{throw Error('Public content must not authenticate');}});
 const env={...settings,ASSETS:{fetch:async r=>{calls.push(r);return new Response('public',{headers:{'Set-Cookie':'untrusted=1',Location:'/room3d.html','Content-Encoding':'identity'}});}}};
 for(const [path,fixed] of [['/','/sandbox.html'],['/index.html','/sandbox.html'],['/sandbox.css','/sandbox.css']]){
  for(const method of ['GET','HEAD']){
   const r=await handler(new Request(origin+path+'?path=/source.tar.gz',{method,headers:{Cookie:'private=synthetic','Cf-Access-Jwt-Assertion':'synthetic'}}),env);
   assert.equal(r.status,200);assert.equal(await r.text(),method==='HEAD'?'':'public');
   assert.match(r.headers.get('Content-Security-Policy'),/default-src 'none'/);
   for(const name of ['Set-Cookie','Location','Content-Encoding'])assert.equal(r.headers.get(name),null);
   const upstream=calls.at(-1);assert.equal(upstream.url,origin+fixed);
   assert.equal(upstream.redirect,'manual');
   assert.equal([...upstream.headers].length,0);
  }
 }
});

test('public dispatch preserves host, method and lifetime boundaries',async()=>{
 let fetched=0;
 const env={...settings,ASSETS:{fetch:async()=>{fetched++;return new Response('public');}}};
 const handler=makeHandler({now:()=>now,authenticate:async()=>({policy:{}})});
 for(const base of ['http://sandbox.briar.codes','https://sandbox.briar.codes:8443','https://elsewhere.invalid'])
  assert.equal((await handler(new Request(base+'/'),env)).status,404);
 for(const method of ['POST','PUT','PATCH','DELETE','OPTIONS'])assert.equal((await handler(new Request(origin+'/',{method}),env)).status,405);
 for(const extra of [{DIGITALTWINS_LIFETIME:'unknown'},{DIGITALTWINS_STOP_AT:new Date(now-1).toISOString()},{DIGITALTWINS_LIFETIME:undefined}])
  assert.equal((await handler(new Request(origin+'/'),{...env,...extra})).status,503);
 assert.equal(fetched,0);
});

test('guests and uninvited users cannot fetch any private content through public route variants',async()=>{
 let fetched=0;
 const env={...settings,ASSETS:{fetch:async()=>{fetched++;return new Response('must stay private');}}};
 for(const auth of [{policy:{}},{user:{sub:'synthetic',email_verified:true},policy:{}},{user:{sub:'synthetic',email_verified:false},policy:{}}]){
  const handler=makeHandler({now:()=>now,authenticate:async()=>auth});
  for(const path of ['/sandbox.html','/sandbox.css/room3d.html','/sandbox.css%2f..%2froom3d.html','/Sandbox.css','//room3d.html','/rooms/alex/','/room3d.html','/room3d.bundle.js','/room3d.css','/room-everyday-pcm.js','/after-the-workbench.wav','/source.tar.gz','/LICENSE','/ATTRIBUTION.md','/THIRD_PARTY_NOTICES.txt','/api/live/room','/api/live/tall','/api/cheerlights','/polycam/alsoldroom/','/polycam/alsnewroom/']){
   for(const method of ['GET','HEAD']){
    const r=await handler(new Request(origin+path,{method}),env);
    assert.equal(r.status,auth.user?403:401,path);if(method==='HEAD')assert.equal(await r.text(),'');
   }
  }
 }
 assert.equal(fetched,0);
});

test('public asset failures cannot redirect visitors or fall back to another document',async()=>{
 const handler=makeHandler({now:()=>now,authenticate:async()=>{throw Error('Unexpected auth');}});
 for(const status of [301,302,404,500]){
  const r=await handler(new Request(origin+'/'),{...settings,ASSETS:{fetch:async()=>new Response('private fallback',{status,headers:{Location:'/room3d.html'}})}});
  assert.equal(r.status,503);assert.equal(r.headers.get('Location'),null);assert.doesNotMatch(await r.text(),/private fallback/);
 }
});

test('a redirect-following asset adapter cannot return a private document to guests',async()=>{
 const handler=makeHandler({now:()=>now,authenticate:async()=>{throw Error('Unexpected auth');}});
 const response=await handler(new Request(origin+'/'),{...settings,ASSETS:{fetch:async r=>r.redirect==='manual'
  ?new Response(null,{status:302,headers:{Location:'/room3d.html'}})
  :new Response('private room document')}});
 assert.equal(response.status,503);assert.doesNotMatch(await response.text(),/private room document/);
 const redirected=new Response('already followed private document');
 Object.defineProperty(redirected,'redirected',{value:true});
 const rejected=await handler(new Request(origin+'/'),{...settings,ASSETS:{fetch:async()=>redirected}});
 assert.equal(rejected.status,503);assert.doesNotMatch(await rejected.text(),/already followed/);
});

test('public footer uses public repository source and legal links, not gated downloads',async()=>{
 const html=await readFile(new URL('../public/sandbox.html',import.meta.url),'utf8');
 for(const path of ['/source.tar.gz','/LICENSE','/ATTRIBUTION.md','/THIRD_PARTY_NOTICES.txt'])assert.ok(!html.includes('href="'+path+'"'));
 for(const path of ['LICENSE','ATTRIBUTION.md','public/THIRD_PARTY_NOTICES.txt'])assert.ok(html.includes('https://github.com/DynamicDevices/ambient-room/blob/main/'+path));
 assert.ok(html.includes('href="https://github.com/DynamicDevices/ambient-room">Source (GPLv3+)</a>'));
});

test('welcome delivers useful text without private media, scripts, tracking or misleading admission',async()=>{
 const html=await readFile(new URL('../public/sandbox.html',import.meta.url),'utf8');
 assert.match(html,/no account needed/i);assert.match(html,/What to try:/);
 assert.match(html,/Create an account or sign in/);assert.match(html,/Verify your email/);assert.match(html,/Ask for access/);
 assert.match(html,/does not grant an invitation/);assert.match(html,/Keep exploring/);
 assert.doesNotMatch(html,/<(?:script|iframe|img|video|audio|canvas)\b/i);
 assert.match(html,/Hans Scharler/);assert.match(html,/Source \(GPLv3\+\)/);
});

test('welcome renders current session controls inline without an account-page detour',async()=>{
 const html=await readFile(new URL('../public/sandbox.html',import.meta.url),'utf8');
 const env={...settings,ASSETS:{fetch:async r=>new Response(r.method==='HEAD'?null:html)}};
 const user={sub:'synthetic|viewer',email:'private@example.invalid',email_verified:true};
 const auth={user,expiresAt:now+60000,policy:{}};
 let calls=0;
 const handler=makeHandler({now:()=>now,authenticate:async()=>{calls++;return auth;}});
 const guest=await handler(new Request(origin+'/'),env);const guestHTML=await guest.text();
 assert.equal(calls,0);assert.match(guestHTML,/>Sign in</);assert.doesNotMatch(guestHTML,/>Sign out</);assert.doesNotMatch(guestHTML,/<script/);
 const signedIn=await handler(new Request(origin+'/',{headers:{Cookie:'__Host-dt_session=synthetic'}}),env);
 const signedInHTML=await signedIn.text();assert.equal(calls,1);
 assert.match(signedInHTML,/role="status">Signed in/);assert.match(signedInHTML,/method="post" action="\/auth\/logout"/);assert.match(signedInHTML,/>Sign out</);
 assert.doesNotMatch(signedInHTML,/href="\/auth\/account|>Sign in</);assert.doesNotMatch(signedInHTML,/private@example|synthetic\|viewer/);
 assert.match(signedIn.headers.get('Content-Security-Policy'),/script-src 'sha256-/);
 assert.match(signedIn.headers.get('Content-Security-Policy'),/connect-src 'self'/);
 assert.match(signedIn.headers.get('Cache-Control'),/no-store/);assert.equal(signedIn.headers.get('Vary'),'Cookie');
});

test('private access guidance stays on the welcome and sign-in retains the chosen experiment',async()=>{
 const html=await readFile(new URL('../public/sandbox.html',import.meta.url),'utf8');
 const env={...settings,ASSETS:{fetch:async()=>new Response(html)}};
 for(const [user,message]of [[undefined,'Sign in to enter this private experiment'],[{sub:'synthetic',email_verified:false},'email is not verified'],[{sub:'synthetic',email_verified:true},'not invited']]){
  const handler=makeHandler({now:()=>now,authenticate:async()=>({user,policy:{}})});
  const response=await handler(new Request(origin+'/?experiment=ambient-room',user?{headers:{Cookie:'__Host-dt_session=synthetic'}}:{}),env);
  assert.equal(response.status,200);assert.equal(response.headers.get('Location'),null);
  const body=await response.text();assert.ok(body.includes(message));assert.match(body,/<h1 id="welcome">Digital Sandbox<\/h1>/);
  assert.doesNotMatch(body,/href="\/auth\/account/);
  if(!user)assert.ok(body.includes('/auth/login?returnTo=%2Frooms%2Falex%2F'));
 }
});
