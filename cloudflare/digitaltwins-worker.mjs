// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {watchHTML,watchCSP} from './site-session-ui.mjs';
import {makeHandler as ambientHandler} from './worker.mjs';
import {ORIGIN, makeAuth, requireResource, privateResponse} from './digitaltwins-auth.mjs';
import {publicShowcase} from './sandbox-public.mjs';
import {ROOM_VISIBILITY, roomVisibility} from './room-visibility.mjs';
import {publicRoomHTML} from './public-room-ui.mjs';
export {TallLamp} from './lamp-live.mjs';

export function makeHandler({authenticate=makeAuth(),now=Date.now,feed,visibility=ROOM_VISIBILITY}={}) {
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
      const showcase=await publicShowcase(request,env,authenticate,visibility);
      if(showcase)return showcase;
    }
    const access=roomVisibility('ambient-room',visibility);
    const householdFeed=['/api/live/tall','/api/live/room'].includes(url.pathname);
    // Publishing remains machine-authenticated in the original handler.
    const isPublic=access==='public'&&!householdFeed&&url.pathname!=='/state';
    if(!access&&url.pathname!=='/state')return privateResponse('Not found',404);
    const response=await ambientHandler({host:new URL(ORIGIN).hostname,publishHost:new URL(ORIGIN).hostname,
      stopAt,ongoing,now,feed,publicAssets:isPublic,assetOverrides:new Map([
        ['/','/sandbox.html'],['/index.html','/sandbox.html'],
        ['/rooms/alex/','/room3d.html'],['/sandbox.css','/sandbox.css']
      ]),viewerSession:async request=>{
        // A bounded rendering session is not an identity or a private-feed grant.
        if(isPublic)return {expiresAt:now()+60_000};
        const auth=await authenticate(request,env);
        const response=requireResource(request,auth,'ambient-room');
        // Force a new policy-checked handshake at least once per minute.
        return response?{response}:{expiresAt:Math.min(auth.expiresAt,now()+60_000)};
      }})(request,env);
    if(['GET','HEAD'].includes(request.method) && response.status===200 && response.headers.get('Content-Type')?.includes('text/html')){
      const headers=new Headers(response.headers);
      for(const name of ['Content-Length','ETag','Content-Encoding'])headers.delete(name);
      let html=await response.text();
      if(isPublic){
        // Never start household sockets in a public scene, even for an invited user.
        html=html.replace(/<meta\s+name="ambient-live"\s+content="[^"]*"\s*\/?\s*>/g,'<meta name="ambient-live" content="demo">');
        html=html
          .replace('Preview artwork only. The live observation page follows the read-only Home Assistant preset.','Preview artwork only. Public rooms use demo household state, not the physical home.')
          .replace(/LIVE OBSERVATION · READ ONLY|TALL LAMP LIVE · OTHER CONTROLS SIMULATED/g,'DEMO HOUSEHOLD STATE · NOT LIVE HOME DATA')
          .replace('PRIVATE PREVIEW · NO HOME CONTROL','PUBLIC ROOM · DEMO HOUSEHOLD STATE')
          .replace(/Read-only room observations\. Missing sources remain unknown\.|The tall lamp follows Home Assistant\. Everything else is a local preview\./g,'Demo household state. These controls do not observe or control the physical home.')
          .replace(/Reported room state is observed read-only\. Modes follow manual HA helpers\. Nothing in your home is controlled\.|The tall lamp’s reported state is observed read-only\. Nothing in your home is controlled\./g,'Demo household state only. The real household feed remains protected.');
        html=html.replace('</header>','<p role="status">Public room · Demo household state, not live home data.</p></header>');
        const decorated=await publicRoomHTML(html,request,env,authenticate,headers.get('Content-Security-Policy'));
        html=decorated.html;headers.set('Content-Security-Policy',decorated.csp);
      }else{
        html=html.replace(/<div data-briar-room-session>[\s\S]*?<\/div>/,'<form class="briar-session-controls" method="post" action="/auth/logout"><span>Signed in</span> <button type="submit">Sign out</button></form>');
        headers.set('Content-Security-Policy',watchCSP(headers.get('Content-Security-Policy')));
        html=watchHTML(html);
      }
      return new Response(request.method==='HEAD'?null:html,{status:response.status,headers});
    }
    return response;
  };
  return async(request,env)=>{
    const response=await handle(request,env);
    return request.method==='HEAD'?new Response(null,{status:response.status,headers:response.headers}):response;
  };
}
export default {fetch:makeHandler()};
