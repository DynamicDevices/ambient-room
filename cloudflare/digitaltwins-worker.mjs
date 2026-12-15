// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {watchHTML,watchCSP} from './site-session-ui.mjs';
import {makeHandler as ambientHandler} from './worker.mjs';
import {ORIGIN, makeAuth, requireResource, privateResponse} from './digitaltwins-auth.mjs';
import {publicShowcase} from './sandbox-public.mjs';
export {TallLamp} from './lamp-live.mjs';

export function makeHandler({authenticate=makeAuth(),now=Date.now,feed}={}) {
  const handle=async (request,env) => {
    // Ongoing operation must be explicit; absent/ambiguous settings fail closed.
    // This does not change the legacy host or its trial cutoff.
    const ongoing=env.DIGITALTWINS_LIFETIME==='ongoing' && env.DIGITALTWINS_STOP_AT==null;
    const validMode=env.DIGITALTWINS_LIFETIME==null||env.DIGITALTWINS_LIFETIME==='trial'||ongoing;
    const stop=env.DIGITALTWINS_STOP_AT, parsedStop=Date.parse(stop||'');
    const canonical=typeof stop==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(stop)
      &&Number.isFinite(parsedStop)&&new Date(parsedStop).toISOString().replace('.000Z','Z')===stop.replace('.000Z','Z');
    const stopAt=ongoing?Infinity:canonical?parsedStop:NaN;
    if(!validMode)return privateResponse('Invalid site lifetime',503);
    const url=new URL(request.url);
    if(url.pathname.startsWith('/auth/')){
      if(url.origin!==ORIGIN)return privateResponse('Not found',404);
      if((!ongoing&&!Number.isFinite(stopAt))||now()>=stopAt)return privateResponse('Trial ended',503);
      const response=(await authenticate(request,env)).response;
      return request.method==='HEAD'?new Response(null,{status:response.status,headers:response.headers}):response;
    }
    // Public explanatory content is deliberately separate from private assets.
    // Keep the same host/lifetime boundary; the machine publisher remains below.
    if(url.origin!==ORIGIN)return privateResponse('Not found',404);
    if((!ongoing&&!Number.isFinite(stopAt))||now()>=stopAt)return privateResponse('Trial ended',503);
    if(['GET','HEAD'].includes(request.method)){
      const showcase=await publicShowcase(request,env,authenticate);
      if(showcase)return showcase;
    }
    const response=await ambientHandler({host:new URL(ORIGIN).hostname,publishHost:new URL(ORIGIN).hostname,
      stopAt,ongoing,now,feed,assetOverrides:new Map([
        ['/','/sandbox.html'],['/index.html','/sandbox.html'],
        ['/rooms/alex/','/room3d.html'],['/sandbox.css','/sandbox.css']
      ]),viewerSession:async request=>{
        const auth=await authenticate(request,env);
        const response=requireResource(request,auth,'ambient-room');
        // Force a new policy-checked handshake at least once per minute.
        return response?{response}:{expiresAt:Math.min(auth.expiresAt,now()+60_000)};
      }})(request,env);
    if(['GET','HEAD'].includes(request.method) && response.status===200 && response.headers.get('Content-Type')?.includes('text/html')){
      const headers=new Headers(response.headers);
      for(const name of ['Content-Length','ETag','Content-Encoding'])headers.delete(name);
      headers.set('Content-Security-Policy',watchCSP(headers.get('Content-Security-Policy')));
      return new Response(request.method==='HEAD'?null:watchHTML(await response.text()),{status:response.status,headers});
    }
    return response;
  };
  return async(request,env)=>{
    const response=await handle(request,env);
    return request.method==='HEAD'?new Response(null,{status:response.status,headers:response.headers}):response;
  };
}
export default {fetch:makeHandler()};
