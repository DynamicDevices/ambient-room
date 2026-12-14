import test from 'node:test';
import assert from 'node:assert/strict';
import {logoutStep,SITES} from '../cloudflare/site-logout.mjs';
const secret='cd'.repeat(32),now=1000;
const cookies=list=>list.map(x=>x.split(';')[0]).join('; ');
const config=origin=>({origin,secret,sessionIdentity:origin===SITES[0]?'__Host-briar_session':'__Host-dt_session',now,providerLogoutURL:'https://briar.uk.auth0.com/v2/logout?returnTo=https%3A%2F%2Fbriar.codes%2F%3Fsignedout%3D1'});
async function flow(source,skew=0) {
  const target=SITES.find(x=>x!==source);
  const a=await logoutStep(new Request(source+'/auth/logout',{method:'POST',headers:{Origin:source}}),config(source));
  const b=await logoutStep(new Request(a.location),{...config(target),now:now+skew});
  const c=await logoutStep(new Request(b.location,{headers:{Cookie:cookies(a.cookies)}}),config(source));
  const d=await logoutStep(new Request(c.location,{headers:{Cookie:cookies(b.cookies)}}),{...config(target),now:now+skew});
  return {source,target,a,b,c,d};
}
test('either host starts one browser-bound sign-out covering both hosts before the provider',async()=>{
  for(const origin of SITES){
    const {a,b,c,d}=await flow(origin);
    assert.equal(a.clearSession,false);assert.equal(b.clearSession,false);
    assert.equal(c.clearSession,true);assert.equal(d.clearSession,true);
    assert.equal(new URL(d.location).origin,'https://briar.uk.auth0.com');
    for(const value of [...a.cookies,...b.cookies])assert.match(value,/Path=\/; Secure; HttpOnly; SameSite=Lax; Max-Age=60$/);
    assert.match(c.cookies[0],/Max-Age=0$/);assert.match(d.cookies[0],/Max-Age=0$/);
  }
});
test('foreign origins and GET cannot initiate logout',async()=>{
  for(const init of [{},{method:'POST',headers:{Origin:'https://evil.invalid'}}])
    await assert.rejects(logoutStep(new Request(SITES[0]+'/auth/logout',init),config(SITES[0])));
});
test('copied URLs without the browser transaction cannot clear sessions',async()=>{
  const {source,target,b,c}=await flow(SITES[0]);
  await assert.rejects(logoutStep(new Request(b.location),config(source)));
  await assert.rejects(logoutStep(new Request(c.location),config(target)));
});
test('tickets reject tampering, expiry, wrong route and unconfigured signing keys',async()=>{
  const {source,target,a,b,c}=await flow(SITES[0]);
  const url=new URL(a.location);url.searchParams.set('ticket',url.searchParams.get('ticket')+'x');
  await assert.rejects(logoutStep(new Request(url),config(target)));
  await assert.rejects(logoutStep(new Request(a.location),{...config(target),now:1061}));
  await assert.rejects(logoutStep(new Request(b.location),{...config(source),secret:'invalid'}));
  await assert.rejects(logoutStep(new Request(a.location.replace('/prepare','/finish'),{headers:{Cookie:cookies(b.cookies)}}),config(target)),/Invalid challenge/);
});
test('changing either session during the handshake fails closed',async()=>{
  const {source,target,a,b,c}=await flow(SITES[0]);
  await assert.rejects(logoutStep(new Request(b.location,{headers:{Cookie:cookies(a.cookies)}}),{...config(source),sessionIdentity:'new-session'}),/Invalid intent|Invalid challenge/);
  await assert.rejects(logoutStep(new Request(c.location,{headers:{Cookie:cookies(b.cookies)}}),{...config(target),sessionIdentity:'new-session'}),/Invalid intent|Invalid challenge/);
});

test('logout tolerates small cross-host clock skew while keeping session bindings distinct',async()=>{
 for(const source of SITES)for(const skew of [-1,1,-30,30]) {
  const {c,d}=await flow(source,skew);assert.equal(c.clearSession,true);assert.equal(d.clearSession,true);
 }
});
