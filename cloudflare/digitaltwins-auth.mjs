// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright 2026 Alex J Lennon. Assisted-by: Briar.
import {watchHTML,watchCSP,logoutTransition,ACCOUNT_CSS,ACCOUNT_STYLE_HASH} from './site-session-ui.mjs';
import {logoutStep} from './site-logout.mjs';
import {createRemoteJWKSet, jwtVerify, customFetch as joseFetch} from 'jose';
import {ServerClient, CookieTransactionStore, StatelessStateStore} from '@auth0/auth0-server-js';

export const ORIGIN = 'https://sandbox.briar.codes';
export const SESSION = '__Host-dt_session';
const TRANSACTION = '__Host-dt_transaction';
const SESSION_SECONDS = 3600;
const cookieName = /^__Host-dt_(?:session|transaction)(?:[._][a-zA-Z0-9_-]+)*$/;

export function privateResponse(body, status = 200, extra = {}) {
  return new Response(body, {status, headers: {
    'Cache-Control': 'private, no-store', 'Vary': 'Cookie',
    'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer',
    'Content-Security-Policy': "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    ...extra,
  }});
}

export function cookieContext(request) {
  const cookies = Object.create(null);
  const raw = request.headers.get('Cookie') || '';
  if (raw.length > 32768) throw new Error('Invalid cookies');
  for (const part of raw.split(';')) {
    const equals = part.indexOf('=');
    if (equals < 0) continue;
    const name = part.slice(0, equals).trim();
    if (!cookieName.test(name)) continue;
    if (Object.hasOwn(cookies, name)) throw new Error('Duplicate cookie');
    cookies[name] = part.slice(equals + 1).trim();
  }
  return {cookies, setCookies: []};
}

// Cloudflare's Web API has no framework cookie adapter. Enforce host-only,
// HTTPS-only cookies here, including SDK transaction cookies and session chunks.
export const cookies = {
  getCookie: (name, context) => context.cookies[name],
  getCookies: context => context.cookies,
  setCookie(name, value, options = {}, context) {
    if (!cookieName.test(name) || !/^[\x21-\x7e]*$/.test(value) || /[;,\\]/.test(value)) {
      throw new Error('Invalid cookie');
    }
    const age = Math.max(0, Math.min(SESSION_SECONDS, Math.floor(options.maxAge ?? SESSION_SECONDS)));
    if (!Number.isFinite(age)) throw new Error('Invalid lifetime');
    context.setCookies.push(`${name}=${value}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=${age}`);
  },
  deleteCookie(name, context) { this.setCookie(name, '', {maxAge: 0}, context); },
};

export function finish(response, context) {
  if (!context?.setCookies.length) return response;
  const headers = new Headers(response.headers);
  for (const cookie of context.setCookies) headers.append('Set-Cookie', cookie);
  return new Response(response.body, {status: response.status, headers});
}

export function returnPath(value) {
  const fallback = '/auth/account';
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || /[\\\x00-\x20]/.test(value)) return fallback;
  const url = new URL(value, ORIGIN);
  if (url.origin !== ORIGIN || url.pathname.startsWith('//') || url.pathname.includes('\\')
    || url.pathname === '/auth' || (url.pathname.startsWith('/auth/') && url.pathname !== '/auth/account')) return fallback;
  return url.pathname + url.search;
}

const invitedRooms = ['alsoldroom','alsnewroom','ambient-room'];
const validEmail = value => typeof value==='string' && value===value.toLowerCase()
  && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
export function accessPolicy(raw) {
  const policy = raw == null ? {} : typeof raw === 'string' ? JSON.parse(raw) : raw;
  if (!policy || Array.isArray(policy) || typeof policy !== 'object') throw new Error('Invalid policy');
  for (const [resource, rule] of Object.entries(policy)) {
    if (!/^[a-z][a-z0-9-]*$/.test(resource) || !rule || !['private', 'registered'].includes(rule.visibility)
      || !Array.isArray(rule.subjects) || rule.subjects.some(s => typeof s !== 'string' || !/^[^\s|]+\|[^\s]+$/.test(s))
      || new Set(rule.subjects).size !== rule.subjects.length
      || (rule.emails!==undefined && (!Array.isArray(rule.emails)||rule.emails.some(s=>!validEmail(s))
        || new Set(rule.emails).size!==rule.emails.length))) throw new Error('Invalid policy');
    if(invitedRooms.includes(resource) && (rule.visibility!=='private'||rule.subjects.length!==0||rule.emails?.length!==7))
      throw new Error('Existing rooms require seven private email invitations');
  }
  const required = ['ambient-room'];
  if(required.some(name=>!Object.hasOwn(policy,name)))throw new Error('Existing room policy is missing');
  const rooms=invitedRooms.filter(name=>Object.hasOwn(policy,name));
  if(rooms.some(name=>policy[name].emails.some(email=>!policy[rooms[0]].emails.includes(email))))
    throw new Error('Existing rooms require the same seven email invitations');
  return policy;
}

export function permits(policy, resource, user) {
  const rule = Object.hasOwn(policy, resource) && policy[resource];
  if (!rule || !user || typeof user.sub !== 'string' || user.email_verified !== true) return false;
  const email=typeof user.email==='string'?user.email.toLowerCase():'';
  if(invitedRooms.includes(resource))return validEmail(email)&&rule.emails?.includes(email)===true;
  return rule.visibility === 'registered' || rule.subjects.includes(user.sub);
}

export function createClient(env, {fetchImpl = fetch} = {}) {
  if (env.AUTH0_DOMAIN !== 'briar.uk.auth0.com' || !/^[a-zA-Z0-9_-]{16,128}$/.test(env.AUTH0_CLIENT_ID || '')
    || typeof env.AUTH0_CLIENT_SECRET !== 'string' || env.AUTH0_CLIENT_SECRET.length < 16
    || !/^[a-f0-9]{64}$/.test(env.AUTH0_SESSION_SECRET || '')) throw new Error('Missing Auth0 settings');
  const stateStore = new StatelessStateStore({secret: env.AUTH0_SESSION_SECRET, rolling: false,
    absoluteDuration: SESSION_SECONDS, inactivityDuration: SESSION_SECONDS,
    cookie: {name: SESSION, secure: true, sameSite: 'lax', path: '/'}}, cookies);
  const issuer='https://briar.uk.auth0.com/';
  const providerFetch=(url,options={})=>{
    const target=new URL(typeof url==='string'?url:url.url??url);
    if(target.origin!==new URL(issuer).origin)throw new Error('Unexpected identity provider');
    return fetchImpl(url,{...options,signal:AbortSignal.timeout(10000)});
  };
  const keys=createRemoteJWKSet(new URL('.well-known/jwks.json',issuer),{[joseFetch]:providerFetch});
  // The SDK validates the authorization response and claims. Explicitly verify
  // the ID-token signature before it can create an authenticated session.
  const verifiedFetch=async(url,options)=>{
    const response=await providerFetch(url,options);
    if(new URL(typeof url==='string'?url:url.url??url).pathname==='/oauth/token'&&response.ok){
      const token=await response.clone().json();
      if(typeof token.id_token!=='string')throw new Error('Missing identity token');
      await jwtVerify(token.id_token,keys,{issuer,audience:env.AUTH0_CLIENT_ID,
        algorithms:['RS256'],requiredClaims:['sub','iss','aud','exp','iat']});
    }
    return response;
  };
  const client = new ServerClient({domain: env.AUTH0_DOMAIN, clientId: env.AUTH0_CLIENT_ID,
    clientSecret: env.AUTH0_CLIENT_SECRET, transactionIdentifier: TRANSACTION, stateIdentifier: SESSION,
    authorizationParams: {redirect_uri: ORIGIN + '/auth/callback', scope: 'openid profile email'},
    transactionStore: new CookieTransactionStore({secret: env.AUTH0_SESSION_SECRET}, cookies), stateStore,
    customFetch: verifiedFetch,
  });
  return {client, stateStore};
}

export function makeAuth({clientFactory = createClient, now = Date.now} = {}) {
  let clientKey, bundle, activeAuth=0;
  const authenticate=async function(request, env) {
    const url = new URL(request.url);
    if (url.origin !== ORIGIN) return {response: privateResponse('Not found', 404)};
    let context, client, stateStore, policy;
    try {
      context = cookieContext(request);
      policy = accessPolicy(env.DIGITALTWINS_ACCESS);
      const key=JSON.stringify([env.AUTH0_DOMAIN,env.AUTH0_CLIENT_ID,env.AUTH0_CLIENT_SECRET,env.AUTH0_SESSION_SECRET]);
      if(!bundle||key!==clientKey){bundle=clientFactory(env);clientKey=key;}
      ({client,stateStore}=bundle);
    } catch { return {response: privateResponse('Sign-in is not configured', 503)}; }
    const respond = response => ({response: finish(response, context)});
    // Bound provider work per isolate; caches persist across login requests.
    const runAuth=async operation=>{
      if(activeAuth>=4)return respond(privateResponse('Sign-in busy; please retry shortly.',429,{'Retry-After':'1'}));
      activeAuth++;try{return await operation();}finally{activeAuth--;}
    };
    const redirect = location => privateResponse(null, 303, {Location: location});
    try {
      if (url.pathname === '/auth/login') {
        if (request.method !== 'GET') return respond(privateResponse('Method not allowed', 405));
        return await runAuth(async()=>{
          const target=await client.startInteractiveLogin({appState:{returnTo:returnPath(url.searchParams.get('returnTo'))}},context);
          return respond(redirect(target.href));
        });
      }
      if (url.pathname === '/auth/callback') {
        if (request.method !== 'GET') return respond(privateResponse('Method not allowed', 405));
        return await runAuth(async()=>{
          const result=await client.completeInteractiveLogin(url,context);
          return respond(redirect(returnPath(result.appState?.returnTo)));
        });
      }
      if (url.pathname === '/auth/logout' || url.pathname.startsWith('/auth/logout/')) {
        if (url.pathname === '/auth/logout' && request.method !== 'POST') return respond(privateResponse('Method not allowed',405));
        if (!/^[a-f0-9]{64}$/.test(env.BRIAR_LOGOUT_SECRET||'')) return respond(privateResponse('Shared sign-out is not configured', 503));
        try {
          const provider = new URL('https://briar.uk.auth0.com/v2/logout');
          provider.searchParams.set('client_id', env.AUTH0_CLIENT_ID);
          provider.searchParams.set('returnTo', 'https://briar.codes/?signedout=1');
          const session=await stateStore.get(SESSION,context);
          const sessionIdentity=session?JSON.stringify({sub:session.user?.sub,createdAt:session.internal?.createdAt,sid:session.internal?.sid,tokens:session.tokenSets}):'';
          const step = await logoutStep(request, {origin:ORIGIN, secret:env.BRIAR_LOGOUT_SECRET,
            sessionIdentity, providerLogoutURL:provider.href});
          let response;
          if (step.clearSession) {
            await stateStore.delete(SESSION, context);
            const transition=await logoutTransition(step.location);
            response=privateResponse(transition.html,200,{'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':transition.csp});
          } else if(request.method==='POST'&&request.headers.get('Accept')==='application/json') {
            // End Fetch locally: do not follow a credentialed cross-host redirect.
            response=privateResponse(JSON.stringify({location:step.location}),200,{'Content-Type':'application/json; charset=utf-8'});
          } else response=redirect(step.location);
          for (const cookie of step.cookies) response.headers.append('Set-Cookie', cookie);
          return respond(response);
        } catch { return respond(privateResponse('Sign-out could not complete. Return to your account and try again.', 403)); }
      }
      if (url.pathname.startsWith('/auth/') && url.pathname !== '/auth/account' && url.pathname !== '/auth/session') return respond(privateResponse('Not found', 404));
      if (url.pathname === '/auth/account' && !['GET','HEAD'].includes(request.method)) return respond(privateResponse('Method not allowed', 405));
      const state = await stateStore.get(SESSION, context);
      if (url.pathname === '/auth/session') {
        if(!['GET','HEAD'].includes(request.method))return respond(privateResponse('Method not allowed',405));
        const active=!!state?.user && Number.isFinite(state.internal?.createdAt)
          && (state.internal.createdAt+SESSION_SECONDS)*1000>now()
          && (state.sessionExpiresAt==null || state.sessionExpiresAt*1000>now());
        return respond(privateResponse(JSON.stringify({authenticated:active}),200,{'Content-Type':'application/json'}));
      }
      if (url.pathname === '/auth/account') {
        const signedIn = state?.user && Number.isFinite(state.internal?.createdAt)
          && (state.internal.createdAt + SESSION_SECONDS) * 1000 > now()
          && (state.sessionExpiresAt == null || state.sessionExpiresAt * 1000 > now());
        const message = signedIn
          ? '<p>You are signed in to Briar. Private rooms require an invitation.</p><div class="briar-account-actions"><a href="https://briar.codes/auth/login?returnTo=%2F">Briar home</a><a href="/">Open Digital Sandbox</a><form method="post" action="/auth/logout"><button type="submit">Sign out</button></form></div>'
          : '<div class="briar-account-actions"><a href="/auth/login">Sign in</a></div>';
        const html='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Your Briar account</title><style>'+ACCOUNT_CSS+'</style><body><main><h1>Your Briar account</h1>' + message + '</main></body></html>';
        const csp="default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; style-src '"+ACCOUNT_STYLE_HASH+"'";
        return respond(privateResponse(signedIn?watchHTML(html):html,200,{'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':signedIn?watchCSP(csp+"; connect-src 'self'"):csp}));
      }
      if (!state?.user) return {context, policy, user: undefined};
      const expiresAt = Math.min((state.internal.createdAt + SESSION_SECONDS) * 1000,
        state.sessionExpiresAt == null ? Infinity : state.sessionExpiresAt * 1000);
      if (!Number.isFinite(expiresAt) || expiresAt <= now()) return {context, policy, user: undefined};
      return {context, policy, user: state.user, expiresAt};
    } catch { return respond(privateResponse('Sign-in failed or session expired. Please sign in again.', 401)); }
  };
  return async(request,env)=>{
    const result=await authenticate(request,env);
    if(request.method==='HEAD'&&result.response)result.response=new Response(null,{status:result.response.status,headers:result.response.headers});
    return result;
  };
}

export function requireResource(request, auth, resource) {
  if (auth.response) return auth.response;
  if (permits(auth.policy, resource, auth.user)) return null;
  if (auth.user) {
    if(request.method==='GET' && request.headers.get('Accept')?.includes('text/html')){
      const verified=auth.user.email_verified===true;
      const title=verified?'This experiment needs an invitation':'Verify your email first';
      const guidance=verified
        ? 'You are signed in, but this account does not have permission for this experiment. Creating an account does not grant an invitation. Ask the person who shared it to invite the account you intend to use. Room and avatar permissions are separate.'
        : 'You are signed in, but your provider has not confirmed a verified email for this account. Follow your provider’s email-verification instructions, then sign out and sign in again to refresh your account. Verification alone does not grant an invitation.';
      const html=`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${title} · Digital Sandbox</title><link rel="stylesheet" href="/sandbox.css"></head><body><a class="skip" href="#access-help">Skip to access help</a><header><a class="brand" href="/">briar<span> / digital sandbox</span></a><nav aria-label="Account"><a class="button" href="/auth/account">Account / switch account</a></nav></header><main id="access-help"><section class="intro"><p class="eyebrow">Your private experiment is still protected</p><h1>${title}</h1><p class="lead">${guidance}</p><p>Already invited? You may be using a different account. Open Account to sign out and choose the invited account. We have not changed your permissions.</p><a class="button" href="/auth/account">Open account</a> <a class="button secondary" href="/">Explore the public sandbox</a></section></main><footer><p>h/t <a href="https://cheerlights.com/live/">Hans Scharler — CheerLights Live / Dial-Up Dusk</a>.</p><a href="https://briar.codes/">Briar home</a></footer></body></html>`;
      return privateResponse(html,403,{'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':"default-src 'none'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"});
    }
    return privateResponse('This room is available only to invited viewers.', 403);
  }
  const url = new URL(request.url);
  if (request.method === 'GET' && request.headers.get('Accept')?.includes('text/html')) {
    return privateResponse(null, 303, {Location: '/auth/login?returnTo=' + encodeURIComponent(returnPath(url.pathname + url.search))});
  }
  return privateResponse('Sign in to view this room.', 401);
}
