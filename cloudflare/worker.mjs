// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {createRemoteJWKSet,jwtVerify} from 'jose';
import {makeCheerLightsFeed} from '../cheerlights.mjs';
import {PUBLISH_HOST,publish} from './lamp-live.mjs';
export {TallLamp} from './lamp-live.mjs';

const HOST='ambient.dynamicdevices.co.uk';
const assets=new Map([
  ['/','/room3d.html'],['/explore/','/room3d.html'],['/room3d.html','/room3d.html'],
  ...['room3d.css','room3d.bundle.js','room3d.bundle.js.LEGAL.txt',
    'room-christmas-pcm-worker.js','room-christmas-pcm.js','room-christmas-score.js','room-score.js',
    'room-everyday-pcm-worker.js','room-everyday-pcm.js','after-the-workbench.wav',
    'LICENSE','ATTRIBUTION.md','THIRD_PARTY_NOTICES.txt','source.tar.gz'].map(name=>['/'+name,'/'+name])
]);
const keysets=new Map();
const cheerlights=makeCheerLightsFeed();

export function accessSettings(env){
  if(!/^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/.test(env.ACCESS_ISSUER??''))throw new Error('Invalid Access issuer');
  if(!/^[a-f0-9]{64}$/.test(env.ACCESS_AUD??''))throw new Error('Invalid Access audience');
  const emails=JSON.parse(env.ACCESS_EMAILS??'null');
  if(!Array.isArray(emails)||emails.length!==7||new Set(emails).size!==7
    ||emails.some(email=>typeof email!=='string'||email.includes('*')||email!==email.toLowerCase()||!/^[a-z0-9.!#$%&'+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,}$/.test(email)))throw new Error('Invalid exact-email allowlist');
  return {issuer:env.ACCESS_ISSUER,audience:env.ACCESS_AUD,emails};
}

function remoteKeys(issuer){
  if(!keysets.has(issuer))keysets.set(issuer,createRemoteJWKSet(new URL(issuer+'/cdn-cgi/access/certs'),{timeoutDuration:5000,cacheMaxAge:300000,cooldownDuration:30000}));
  return keysets.get(issuer);
}

function protect(response,head=false){
  const headers=new Headers(response.headers);
  headers.set('Cache-Control','private, no-store');
  headers.set('Vary','Cookie');
  headers.set('X-Content-Type-Options','nosniff');
  headers.set('Referrer-Policy','no-referrer');
  headers.set('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'");
  return new Response(head?null:response.body,{status:response.status,headers});
}

// Cloudflare Access is the outer gate. Verify its signature again here so an
// alternate route, service binding or forged identity header cannot serve assets.
export const TRIAL_END=Date.parse('2026-12-12T00:47:12Z');
export function makeHandler({keys=remoteKeys,feed=cheerlights,now=Date.now,host=HOST,
  publishHost=PUBLISH_HOST,stopAt=TRIAL_END,ongoing=false,viewerSession,assetOverrides=new Map(),publicAssets=false}={}){
  return async function(request,env){
    const url=new URL(request.url),head=request.method==='HEAD';
    const reject=(message,status)=>protect(new Response(message,{status}),head);
    // Both viewer and signed machine routes stop at the approved boundary.
    // Existing sockets receive the same upper bound below, not just JWT expiry.
    if(!(Number.isFinite(stopAt)||(ongoing&&stopAt===Infinity))||now()>=stopAt)return reject('Trial ended',503);
    if(url.protocol==='https:'&&url.hostname===publishHost&&!url.port
      &&(publishHost!==host||url.pathname==='/state'))return protect(await publish(request,env));
    if(url.protocol!=='https:'||url.hostname!==host||url.port)return reject('Not found',404);
    if(!['GET','HEAD'].includes(request.method))return reject('Method not allowed',405);
    let sessionExpires;
    if(viewerSession){
      const session=await viewerSession(request,env);
      if(session.response)return head?new Response(null,{status:session.response.status,headers:session.response.headers}):session.response;
      sessionExpires=Math.min(session.expiresAt,stopAt);
      if(!Number.isFinite(sessionExpires)||sessionExpires<=now())return reject('Session expired',401);
    }else{
    let settings;
    try{settings=accessSettings(env);}catch{return reject('Private preview not configured',503);}
    const assertion=request.headers.get('Cf-Access-Jwt-Assertion');
    if(!assertion||assertion.length>16384)return reject('Sign in through Cloudflare Access',401);
    try{
      const {payload}=await jwtVerify(assertion,keys(settings.issuer),{
        issuer:settings.issuer,audience:settings.audience,algorithms:['RS256'],
        requiredClaims:['sub','email','exp','iat','iss','aud'],clockTolerance:5,maxTokenAge:'24h'
      });
      if(payload.type!=='app'||typeof payload.sub!=='string'||!payload.sub
        ||typeof payload.email!=='string'||!settings.emails.includes(payload.email.toLowerCase()))return reject('Not permitted',403);
      sessionExpires=Math.min(payload.exp*1000,stopAt);
      if(sessionExpires<=Date.now())return reject('Session expired',401);
    }catch{return reject('Invalid or expired access session',401);}
    }
    if(['/api/live/tall','/api/live/room'].includes(url.pathname)){
      if(request.method!=='GET'||url.search||request.headers.get('Upgrade')?.toLowerCase()!=='websocket')return reject('WebSocket required',400);
      if(request.headers.get('Origin')!=='https://'+host)return reject('Not permitted',403);
      if(!env.TALL_LAMP)return reject('Live feed not configured',503);
      const view=url.pathname==='/api/live/room'?'room-view':'view';
      const response=await env.TALL_LAMP.get(env.TALL_LAMP.idFromName('tall-lamp')).fetch('https://lamp/'+view,{
        headers:{Upgrade:'websocket','X-Session-Expires':String(sessionExpires)}});
      if(response.status!==101)return protect(response);
      const headers=new Headers(protect(new Response(null)).headers);
      return new Response(null,{status:101,webSocket:response.webSocket,headers});
    }
    if(url.pathname==='/api/cheerlights'){
      return protect(Response.json(await feed()),head);
    }
    const path=assetOverrides.get(url.pathname)??assets.get(url.pathname);
    if(!path)return reject('Not found',404);
    const assetURL=new URL(path,url.origin);
    // Drop query parameters and inbound cookies/identity headers at the binding.
    const response=await env.ASSETS.fetch(new Request(assetURL,{method:request.method,redirect:publicAssets?'manual':'follow'}));
    if(publicAssets&&(response.redirected||response.status>=300&&response.status<400))return reject('Room unavailable',503);
    return protect(response,head);
  };
}

export default {fetch:makeHandler()};
