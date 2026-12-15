import test from 'node:test';
import assert from 'node:assert/strict';
import {ORIGIN, SESSION, cookies, cookieContext, createClient, makeAuth, permits, accessPolicy, returnPath, finish, privateResponse, requireResource} from '../cloudflare/digitaltwins-auth.mjs';

import {env, sessionCookie} from './digitaltwins-fixtures.mjs';

test('JSON logout initiation stays local and never accepts null or foreign origins',async()=>{
  let cleared=false;
  const auth=makeAuth({clientFactory:()=>({stateStore:{get:async()=>undefined,delete:async()=>{cleared=true;}},client:{}})});
  for(const origin of [undefined,'null','https://evil.invalid']){
    const {response}=await auth(new Request(ORIGIN+'/auth/logout',{method:'POST',headers:{Accept:'application/json',...(origin?{Origin:origin}:{})}}),env);
    assert.equal(response.status,403);assert.equal(response.headers.get('Set-Cookie'),null);
  }
  const {response}=await auth(new Request(ORIGIN+'/auth/logout',{method:'POST',headers:{Accept:'application/json',Origin:ORIGIN}}),env);
  assert.equal(response.status,200);assert.equal(response.headers.get('Location'),null);
  assert.match(response.headers.get('Content-Type'),/application\/json/);
  assert.match(response.headers.get('Cache-Control'),/no-store/);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'),null);
  assert.match(response.headers.getSetCookie()[0],/^__Host-briar_logout_intent=.*Secure; HttpOnly; SameSite=Lax/);
  const next=new URL((await response.json()).location);
  assert.equal(next.origin,'https://briar.codes');assert.equal(next.pathname,'/auth/logout/prepare');
  assert.equal(cleared,false);
});

test('real SDK encrypted session is readable, host-only and bounded',async()=>{
  const cookie=await sessionCookie();
  assert.ok(!cookie.includes('google-oauth2'));
  const result=await makeAuth()(new Request(ORIGIN+'/polycam/alsoldroom/',{headers:{Cookie:cookie}}),env);
  assert.equal(result.user.sub,'google-oauth2|viewer');
  assert.ok(result.expiresAt>Date.now() && result.expiresAt<=Date.now()+3600000);
  const context=cookieContext(new Request(ORIGIN));
  cookies.setCookie(SESSION,'test',{domain:'.briar.codes',secure:false,httpOnly:false,sameSite:'none',path:'/other',maxAge:999999},context);
  assert.equal(context.setCookies[0],SESSION+'=test; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600');
  assert.equal(finish(privateResponse('ok'),context).headers.getSetCookie().length,1);
});

test('invalid session never supplies identity; unconfigured issuer fails closed',async()=>{
  const auth=makeAuth();
  const bad=await auth(new Request(ORIGIN,{headers:{Cookie:SESSION+'=invalid'}}),env);
  assert.equal(bad.user,undefined);
  const cfg=await auth(new Request(ORIGIN),{...env,AUTH0_DOMAIN:'other.auth0.com'});
  assert.equal(cfg.response.status,503);
  const expired=await auth(new Request(ORIGIN,{headers:{Cookie:await sessionCookie(undefined,7200)}}),env);
  assert.ok(expired.response?.status===401 || expired.user===undefined);
});

test('duplicate application cookies and injected cookie values are rejected',()=>{
  assert.throws(()=>cookieContext(new Request(ORIGIN,{headers:{Cookie:SESSION+'=one; '+SESSION+'=two'}})));
  const context=cookieContext(new Request(ORIGIN));
  assert.throws(()=>cookies.setCookie(SESSION,'x; Domain=example.com',{},context),/Invalid cookie/);
  assert.deepEqual(context.setCookies,[]);
});

test('only the seven verified email invitations grant existing room access',()=>{
 const policy=accessPolicy(env.DIGITALTWINS_ACCESS);
 for(const provider of ['google-oauth2','github','auth0']) for(const room of ['alsoldroom','alsnewroom','ambient-room'])
  for(const email of policy[room].emails)
   assert.equal(permits(policy,room,{sub:provider+'|first-login',email,email_verified:true}),true);
 for(const user of [undefined,{sub:'auth0|viewer',email:'viewer@example.invalid'},
  {sub:'auth0|viewer',email:'viewer@example.invalid',email_verified:false},
  {sub:'auth0|viewer',email:'viewer@example.invalid',email_verified:'true'},
  {sub:'google-oauth2|viewer',email:'outsider@example.invalid',email_verified:true},
  {sub:'auth0|new-user',email_verified:true,role:'admin'}])
  assert.equal(permits(policy,'alsoldroom',user),false);
 assert.equal(permits(policy,'alsoldroom',{sub:'auth0|first-login',email:'VIEWER@EXAMPLE.INVALID',email_verified:true}),true);
 assert.equal(permits({},'alsoldroom',{sub:'auth0|viewer',email:'viewer@example.invalid',email_verified:true}),false);
});

test('registered visibility requires verified login and current policy governs existing cookies',()=>{
  const user={sub:'github|viewer',email_verified:true};
  assert.equal(permits(accessPolicy({...JSON.parse(env.DIGITALTWINS_ACCESS),demo:{visibility:'registered',subjects:[]}}),'demo',user),true);
  assert.equal(permits(accessPolicy({...JSON.parse(env.DIGITALTWINS_ACCESS),demo:{visibility:'private',subjects:[]}}),'demo',user),false);
});

test('return locations cannot leave this origin or loop into authentication',()=>{
  for(const p of ['/auth','https://example.com','//example.com','/\\example.com','/auth/logout','/auth/login?returnTo=/','/..//example.com','/%2e%2e//example.com']) assert.equal(returnPath(p),'/auth/account');
  assert.equal(returnPath('/polycam/alsoldroom/?view=1'),'/polycam/alsoldroom/?view=1');
});

test('login callback routing delegates to SDK and logout requires same-origin POST',async()=>{
  let completed=false,logout=false;
  const auth=makeAuth({clientFactory:()=>({stateStore:{get:async()=>undefined},client:{
    startInteractiveLogin:async(options)=>{assert.equal(options.appState.returnTo,'/auth/account');return new URL('https://briar.uk.auth0.com/authorize');},
    completeInteractiveLogin:async()=>{completed=true;return {appState:{returnTo:'//example.com'}};},
    logout:async()=>{logout=true;return new URL('https://briar.uk.auth0.com/logout');},
  }})});
  const login=await auth(new Request(ORIGIN+'/auth/login?returnTo=//example.com'),env);
  assert.equal(login.response.headers.get('Location'),'https://briar.uk.auth0.com/authorize');
  const callback=await auth(new Request(ORIGIN+'/auth/callback?code=synthetic'),env);
  assert.equal(completed,true);assert.equal(callback.response.headers.get('Location'),'/auth/account');
  assert.equal((await auth(new Request(ORIGIN+'/auth/logout'),env)).response.status,405);
  assert.equal((await auth(new Request(ORIGIN+'/auth/logout',{method:'POST',headers:{Origin:'https://example.com'}}),env)).response.status,403);
  assert.equal(logout,false);
  assert.equal((await auth(new Request(ORIGIN+'/auth/logout',{method:'POST',headers:{Origin:ORIGIN}}),env)).response.status,303);
  assert.equal(logout,false); // Provider logout happens only after both host sessions are cleared.
});

test('policy accepts JSON objects from settings and JSON strings from Worker bindings',()=>{
 const policy=JSON.parse(env.DIGITALTWINS_ACCESS);
 assert.deepEqual(accessPolicy(policy),accessPolicy(JSON.stringify(policy)));
 for(const value of [false,3,[],{room:{visibility:'private',subjects:['invalid']}}]) assert.throws(()=>accessPolicy(value));
});

test('denied signed-in navigation offers account recovery while assets remain plain denied',async()=>{
 const auth={user:{sub:'auth0|not-invited',email_verified:true},policy:accessPolicy(env.DIGITALTWINS_ACCESS)};
 const page=requireResource(new Request(ORIGIN+'/polycam/alsoldroom/',{headers:{Accept:'text/html'}}),auth,'alsoldroom');
 assert.equal(page.status,403);assert.match(await page.text(),/href="\/auth\/account"/);
 const asset=requireResource(new Request(ORIGIN+'/polycam/alsoldroom/room.glb'),auth,'alsoldroom');
 assert.equal(asset.status,403);assert.doesNotMatch(await asset.text(),/<a /);
});

test('access recovery distinguishes verification from invitation without exposing identities',async()=>{
 const policy=accessPolicy(env.DIGITALTWINS_ACCESS);
 for(const [email_verified,heading]of [[false,'Verify your email first'],[undefined,'Verify your email first'],[true,'This experiment needs an invitation']]){
  const auth={user:{sub:'synthetic|denied',email:'private-identity@example.invalid',email_verified},policy};
  const request=new Request(ORIGIN+'/rooms/alex/',{headers:{Accept:'text/html'}});
  const response=requireResource(request,auth,'ambient-room');
  assert.equal(response.status,403);
  const html=await response.text();assert.ok(html.includes('<h1>'+heading+'</h1>'));
  assert.match(html,/href="\/sandbox.css"/);assert.match(html,/Explore the public sandbox/);
  assert.match(html,/sign out/);assert.match(html,/Hans Scharler/);
  assert.doesNotMatch(html,/private-identity|viewer@example|synthetic\|denied|<script/);
  assert.match(response.headers.get('Content-Security-Policy'),/style-src 'self'/);
  assert.match(response.headers.get('Cache-Control'),/no-store/);
  assert.equal(permits(policy,'ambient-room',auth.user),false);
 }
});

test('account controls are styled with an exact CSS hash and retain native link/form semantics',async()=>{
 const {ACCOUNT_CSS,ACCOUNT_STYLE_HASH}=await import('../cloudflare/site-session-ui.mjs');
 for(const signedIn of [false,true]){
  const result=await makeAuth()(new Request(ORIGIN+'/auth/account',signedIn?{headers:{Cookie:await sessionCookie()}}:{}),env);
  const html=await result.response.text(),csp=result.response.headers.get('Content-Security-Policy');
  assert.equal(result.response.status,200);
  assert.ok(html.includes('<style>'+ACCOUNT_CSS+'</style>'));
  assert.ok(csp.includes("style-src '"+ACCOUNT_STYLE_HASH+"'"));
  assert.ok(csp.includes("default-src 'none'"));assert.doesNotMatch(csp,/unsafe-inline|unsafe-eval/);
  assert.match(html,/class="briar-account-actions"/);
  if(signedIn)assert.match(html,/<form method="post" action="\/auth\/logout"><button type="submit">Sign out<\/button>/);
  else assert.match(html,/<a href="\/auth\/login">Sign in<\/a>/);
  assert.doesNotMatch(html,/role="button"|onclick=/);
 }
 for(const style of ['min-height:44px','border-radius:.5rem',':focus-visible',':hover'])assert.ok(ACCOUNT_CSS.includes(style));
});

test('signed-in account permits its same-origin session check',async()=>{
 const result=await makeAuth()(new Request(ORIGIN+'/auth/account',{headers:{Cookie:await sessionCookie()}}),env);
 assert.equal(result.response.status,200);
 assert.match(result.response.headers.get('Content-Security-Policy'),/connect-src 'self'/);
});

test('private invitation configuration rejects missing, extra, duplicate or mismatched viewers',()=>{
 const baseline=JSON.parse(env.DIGITALTWINS_ACCESS);
 for(const room of ['alsoldroom','alsnewroom','ambient-room']) {
  for(const change of [r=>r.emails.pop(),r=>r.emails.push('extra@example.invalid'),
   r=>r.emails[1]=r.emails[0],r=>r.emails[0]='different@example.invalid',
   r=>r.emails[0]='bad-address',r=>r.emails[0]='VIEWER@example.invalid',
   r=>r.visibility='registered',r=>r.subjects.push('auth0|bypass')]) {
   const policy=structuredClone(baseline);change(policy[room]);assert.throws(()=>accessPolicy(policy));
  }
 }
 assert.throws(()=>accessPolicy({}));
});

test('provider work is bounded and clients refresh only when credential settings change',async()=>{
 let factories=0,release;const waiting=new Promise(resolve=>{release=resolve;});
 const auth=makeAuth({clientFactory:()=>{factories++;return {client:{startInteractiveLogin:async()=>{await waiting;return new URL('https://briar.uk.auth0.com/authorize');}},stateStore:{get:async()=>undefined}};}});
 const request=()=>new Request(ORIGIN+'/auth/login');
 const pending=Array.from({length:4},()=>auth(request(),env));
 const blocked=await auth(request(),env);assert.equal(blocked.response.status,429);assert.equal(factories,1);
 release();for(const result of await Promise.all(pending))assert.equal(result.response.status,303);
 assert.equal((await auth(request(),env)).response.status,303);assert.equal(factories,1);
 await auth(request(),{...env,AUTH0_CLIENT_SECRET:'different-synthetic-secret'});assert.equal(factories,2);
});
test('HEAD account and session match GET status and all auth denials are bodyless',async()=>{
 const auth=makeAuth();
 for(const path of ['/auth/account','/auth/session']) {
  const get=await auth(new Request(ORIGIN+path),env);
  const head=await auth(new Request(ORIGIN+path,{method:'HEAD'}),env);
  assert.equal(head.response.status,get.response.status);assert.equal(await head.response.text(),'');
 }
 for(const [url,settings] of [[ORIGIN+'/auth/account',{}],['https://wrong.invalid/auth/account',env]]) {
  const result=await auth(new Request(url,{method:'HEAD'}),settings);assert.equal(await result.response.text(),'');
 }
});

test('malformed logout keys fail as configuration errors before starting a handshake',async()=>{
 const result=await makeAuth()(new Request(ORIGIN+'/auth/logout',{method:'POST',headers:{Origin:ORIGIN}}),{...env,BRIAR_LOGOUT_SECRET:'not-a-key'});
 assert.equal(result.response.status,503);assert.equal(result.response.headers.get('Location'),null);
 assert.ok(!result.response.headers.getSetCookie().some(c=>c.includes('logout_intent')));
});
