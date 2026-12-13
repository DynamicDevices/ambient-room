// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright 2026 Alex J Lennon. Assisted-by: Briar.
import {ServerClient, CookieTransactionStore, StatelessStateStore} from '@auth0/auth0-server-js';

export const ORIGIN = 'https://digitaltwins.briar.codes';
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

export function accessPolicy(raw) {
  const policy = raw == null ? {} : typeof raw === 'string' ? JSON.parse(raw) : raw;
  if (!policy || Array.isArray(policy) || typeof policy !== 'object') throw new Error('Invalid policy');
  for (const [resource, rule] of Object.entries(policy)) {
    if (!/^[a-z][a-z0-9-]*$/.test(resource) || !rule || !['private', 'registered'].includes(rule.visibility)
      || !Array.isArray(rule.subjects) || rule.subjects.some(s => typeof s !== 'string' || !/^[^\s|]+\|[^\s]+$/.test(s))
      || new Set(rule.subjects).size !== rule.subjects.length) throw new Error('Invalid policy');
  }
  for (const resource of ['alsoldroom', 'alsnewroom']) {
    const rule = Object.hasOwn(policy, resource) && policy[resource];
    if (rule && (rule.visibility !== 'private' || rule.subjects.length !== 7)) {
      throw new Error('Existing rooms require seven private viewers');
    }
  }
  return policy;
}

export function permits(policy, resource, user) {
  const rule = Object.hasOwn(policy, resource) && policy[resource];
  if (!rule || !user || typeof user.sub !== 'string' || user.email_verified !== true) return false;
  return rule.visibility === 'registered' || rule.subjects.includes(user.sub);
}

export function createClient(env, {fetchImpl = fetch} = {}) {
  if (env.AUTH0_DOMAIN !== 'briar.uk.auth0.com' || !/^[a-zA-Z0-9_-]{16,128}$/.test(env.AUTH0_CLIENT_ID || '')
    || typeof env.AUTH0_CLIENT_SECRET !== 'string' || env.AUTH0_CLIENT_SECRET.length < 16
    || !/^[a-f0-9]{64}$/.test(env.AUTH0_SESSION_SECRET || '')) throw new Error('Missing Auth0 settings');
  const stateStore = new StatelessStateStore({secret: env.AUTH0_SESSION_SECRET, rolling: false,
    absoluteDuration: SESSION_SECONDS, inactivityDuration: SESSION_SECONDS,
    cookie: {name: SESSION, secure: true, sameSite: 'lax', path: '/'}}, cookies);
  const client = new ServerClient({domain: env.AUTH0_DOMAIN, clientId: env.AUTH0_CLIENT_ID,
    clientSecret: env.AUTH0_CLIENT_SECRET, transactionIdentifier: TRANSACTION, stateIdentifier: SESSION,
    authorizationParams: {redirect_uri: ORIGIN + '/auth/callback', scope: 'openid profile email'},
    transactionStore: new CookieTransactionStore({secret: env.AUTH0_SESSION_SECRET}, cookies), stateStore,
    customFetch: (url, options) => fetchImpl(url, {...options, signal: AbortSignal.timeout(10000)}),
  });
  return {client, stateStore};
}

export function makeAuth({clientFactory = createClient, now = Date.now} = {}) {
  return async function authenticate(request, env) {
    const url = new URL(request.url);
    if (url.origin !== ORIGIN) return {response: privateResponse('Not found', 404)};
    let context, client, stateStore, policy;
    try {
      context = cookieContext(request);
      policy = accessPolicy(env.DIGITALTWINS_ACCESS);
      ({client, stateStore} = clientFactory(env));
    } catch { return {response: privateResponse('Sign-in is not configured', 503)}; }
    const respond = response => ({response: finish(response, context)});
    const redirect = location => privateResponse(null, 303, {Location: location});
    try {
      if (url.pathname === '/auth/login') {
        if (request.method !== 'GET') return respond(privateResponse('Method not allowed', 405));
        const target = await client.startInteractiveLogin({appState: {returnTo: returnPath(url.searchParams.get('returnTo'))}}, context);
        return respond(redirect(target.href));
      }
      if (url.pathname === '/auth/callback') {
        if (request.method !== 'GET') return respond(privateResponse('Method not allowed', 405));
        const result = await client.completeInteractiveLogin(url, context);
        return respond(redirect(returnPath(result.appState?.returnTo)));
      }
      if (url.pathname === '/auth/logout') {
        if (request.method !== 'POST') return respond(privateResponse('Method not allowed', 405));
        if (request.headers.get('Origin') !== ORIGIN) return respond(privateResponse('Not permitted', 403));
        const target = await client.logout({returnTo: ORIGIN + '/auth/account'}, context);
        return respond(redirect(target.href));
      }
      if (url.pathname.startsWith('/auth/') && url.pathname !== '/auth/account') return respond(privateResponse('Not found', 404));
      if (url.pathname === '/auth/account' && request.method !== 'GET') return respond(privateResponse('Method not allowed', 405));
      const state = await stateStore.get(SESSION, context);
      if (url.pathname === '/auth/account') {
        const signedIn = state?.user && Number.isFinite(state.internal?.createdAt)
          && (state.internal.createdAt + SESSION_SECONDS) * 1000 > now()
          && (state.sessionExpiresAt == null || state.sessionExpiresAt * 1000 > now());
        const message = signedIn
          ? '<p>You are signed in. Private rooms require an invitation.</p><p><a href="/">Open ambient room</a></p><form method="post" action="/auth/logout"><button>Sign out</button></form>'
          : '<p><a href="/auth/login">Sign in or create an account</a></p>';
        return respond(privateResponse('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Digital twins account</title><body><main><h1>Digital twins account</h1>' + message + '</main></body></html>', 200, {'Content-Type':'text/html; charset=utf-8'}));
      }
      if (!state?.user) return {context, policy, user: undefined};
      const expiresAt = Math.min((state.internal.createdAt + SESSION_SECONDS) * 1000,
        state.sessionExpiresAt == null ? Infinity : state.sessionExpiresAt * 1000);
      if (!Number.isFinite(expiresAt) || expiresAt <= now()) return {context, policy, user: undefined};
      return {context, policy, user: state.user, expiresAt};
    } catch { return respond(privateResponse('Sign-in failed or session expired. Please sign in again.', 401)); }
  };
}

export function requireResource(request, auth, resource) {
  if (auth.response) return auth.response;
  if (permits(auth.policy, resource, auth.user)) return null;
  if (auth.user) return privateResponse('This room is available only to invited viewers.', 403);
  const url = new URL(request.url);
  if (request.method === 'GET' && request.headers.get('Accept')?.includes('text/html')) {
    return privateResponse(null, 303, {Location: '/auth/login?returnTo=' + encodeURIComponent(returnPath(url.pathname + url.search))});
  }
  return privateResponse('Sign in to view this room.', 401);
}
