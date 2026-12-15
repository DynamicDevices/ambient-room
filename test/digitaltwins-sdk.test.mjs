import {logoutStep} from '../cloudflare/site-logout.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPair,exportJWK,SignJWT} from 'jose';
import {ORIGIN,createClient,makeAuth} from '../cloudflare/digitaltwins-auth.mjs';
import {env} from './digitaltwins-fixtures.mjs';

test('real SDK login, callback and logout use protected cookies and PKCE with a synthetic issuer',async()=>{
  const issuer='https://briar.uk.auth0.com/';
  const {privateKey,publicKey}=await generateKeyPair('RS256');
  const jwk={...await exportJWK(publicKey),kid:'synthetic',alg:'RS256',use:'sig'};
  let authorization,tokenRequests=0,callbackError,tokenFault,discoveryRequests=0;
  const wrongKey=(await generateKeyPair('RS256')).privateKey;
  const fetchImpl=async(input,options={})=>{
    const url=new URL(typeof input==='string'?input:input.url??input);
    assert.equal(url.origin,'https://briar.uk.auth0.com');
    if(url.pathname==='/.well-known/openid-configuration'){discoveryRequests++;return Response.json({issuer,
      authorization_endpoint:issuer+'authorize',token_endpoint:issuer+'oauth/token',
      jwks_uri:issuer+'.well-known/jwks.json',end_session_endpoint:issuer+'oidc/logout',
      response_types_supported:['code'],subject_types_supported:['public'],
      id_token_signing_alg_values_supported:['RS256'],
      token_endpoint_auth_methods_supported:['client_secret_post','client_secret_basic'],
      code_challenge_methods_supported:['S256']});}
    if(url.pathname==='/.well-known/jwks.json')return Response.json({keys:[jwk]});
    if(url.pathname==='/oauth/token'){
      tokenRequests++;
      const form=new URLSearchParams(options.body);
      assert.equal(form.get('code'),'synthetic-code');
      const challenge=Buffer.from(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(form.get('code_verifier')))).toString('base64url');
      assert.equal(challenge,authorization.searchParams.get('code_challenge'));
      const claims={email:'viewer@example.invalid',email_verified:true};
      const nonce=authorization.searchParams.get('nonce');if(nonce)claims.nonce=nonce;
      const token=await new SignJWT(claims).setProtectedHeader({alg:'RS256',kid:'synthetic'})
        .setIssuer(tokenFault==='issuer'?'https://wrong.invalid/':issuer).setAudience(tokenFault==='audience'?'wrong-client':env.AUTH0_CLIENT_ID).setSubject('google-oauth2|viewer')
        .setIssuedAt().setExpirationTime(tokenFault==='expiry'?Math.floor(Date.now()/1000)-3600:'1h').sign(tokenFault==='signature'?wrongKey:privateKey);
      return Response.json({access_token:'synthetic-access-token',token_type:'Bearer',expires_in:3600,id_token:token,scope:'openid profile email'});
    }
    throw new Error('Unexpected synthetic issuer request: '+url.pathname);
  };
  const auth=makeAuth({clientFactory:settings=>{
    const result=createClient(settings,{fetchImpl});
    const complete=result.client.completeInteractiveLogin.bind(result.client);
    result.client.completeInteractiveLogin=async(...args)=>{try{return await complete(...args);}catch(error){callbackError=error;throw error;}};
    return result;
  }});
  const login=await auth(new Request(ORIGIN+'/auth/login'),env);
  assert.equal(login.response.status,303);
  authorization=new URL(login.response.headers.get('Location'));
  assert.equal(authorization.searchParams.get('code_challenge_method'),'S256');
  const transactions=login.response.headers.getSetCookie();assert.ok(transactions.length>0);
  for(const cookie of transactions)assert.match(cookie,/Path=\/; Secure; HttpOnly; SameSite=Lax/);
  const cookieHeader=list=>list.map(x=>x.split(';')[0]).join('; ');
  const callback=new URL(ORIGIN+'/auth/callback?code=synthetic-code');
  if(authorization.searchParams.has('state'))callback.searchParams.set('state',authorization.searchParams.get('state'));
  const wrong=await auth(new Request(ORIGIN+'/auth/callback?code=synthetic-code&state=wrong',{headers:{Cookie:cookieHeader(transactions)}}),env);
  assert.equal(wrong.response.status,401);assert.equal(tokenRequests,0);
  const completed=await auth(new Request(callback,{headers:{Cookie:cookieHeader(transactions)}}),env);
  assert.equal(completed.response.status,303,callbackError?.message);assert.equal(tokenRequests,1);
  const sessions=completed.response.headers.getSetCookie().filter(x=>x.startsWith('__Host-dt_session'));
  assert.ok(sessions.length>0);assert.ok(sessions.every(x=>!x.includes('viewer@example.invalid')));
  const request=new Request(ORIGIN+'/polycam/alsoldroom/',{headers:{Cookie:cookieHeader(sessions)}});
  assert.equal((await auth(request,env)).user.sub,'google-oauth2|viewer');
  const account=await auth(new Request(ORIGIN+'/auth/account',{headers:{Cookie:cookieHeader(sessions)}}),env);
  assert.equal(account.response.status,303);assert.equal(account.response.headers.get('Location'),'/');
  const logout=await auth(new Request(ORIGIN+'/auth/logout',{method:'POST',headers:{Origin:ORIGIN,Cookie:cookieHeader(sessions)}}),env);
  assert.equal(logout.response.status,303);
  const startCookies=logout.response.headers.getSetCookie();
  assert.ok(startCookies.some(x=>x.startsWith('__Host-briar_logout_intent=')));
  const prepared=await logoutStep(new Request(logout.response.headers.get('Location')),{
    origin:'https://briar.codes',secret:env.BRIAR_LOGOUT_SECRET,sessionIdentity:'__Host-briar_session',
    providerLogoutURL:'https://briar.uk.auth0.com/v2/logout'});
  const authorized=await auth(new Request(prepared.location,{headers:{Cookie:cookieHeader([...sessions,...startCookies])}}),env);
  assert.equal(authorized.response.status,200);
  assert.ok(authorized.response.headers.getSetCookie().some(x=>x.startsWith('__Host-dt_session')&&x.endsWith('Max-Age=0')));
  const finished=await logoutStep(new Request((await authorized.response.text()).match(/href="([^"]+)"/)[1].replaceAll('&amp;','&'),{headers:{Cookie:cookieHeader(prepared.cookies)}}),{
    origin:'https://briar.codes',secret:env.BRIAR_LOGOUT_SECRET,sessionIdentity:'__Host-briar_session',
    providerLogoutURL:'https://briar.uk.auth0.com/v2/logout'});
  assert.equal(finished.clearSession,true);
  assert.equal(new URL(finished.location).origin,'https://briar.uk.auth0.com');
  for(tokenFault of ['issuer','audience','signature','expiry']) {
    const attempt=await auth(new Request(ORIGIN+'/auth/login'),env);
    authorization=new URL(attempt.response.headers.get('Location'));
    const target=new URL(ORIGIN+'/auth/callback?code=synthetic-code');
    if(authorization.searchParams.has('state'))target.searchParams.set('state',authorization.searchParams.get('state'));
    const rejected=await auth(new Request(target,{headers:{Cookie:cookieHeader(attempt.response.headers.getSetCookie())}}),env);
    assert.equal(rejected.response.status,401,tokenFault);
    assert.ok(!rejected.response.headers.getSetCookie().some(c=>c.startsWith('__Host-dt_session')&&!c.includes('Max-Age=0')),tokenFault);
  }
  assert.equal(discoveryRequests,1,'provider discovery is reused across login starts');
});
