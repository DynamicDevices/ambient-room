// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// These are the entire public surface, not a prefix or an ASSETS fallback.
import {permits} from './digitaltwins-auth.mjs';
import {watchHTML,watchCSP} from './site-session-ui.mjs';
import {ROOM_VISIBILITY, roomVisibility, roomAccessLabel} from './room-visibility.mjs';
const experiments=new Map([['ambient-room','/rooms/alex/'],['alsoldroom','/polycam/alsoldroom/'],['alsnewroom','/polycam/alsnewroom/']]);
const assets=new Map([
  ['/',{path:'/sandbox.html',type:'text/html; charset=utf-8'}],
  ['/index.html',{path:'/sandbox.html',type:'text/html; charset=utf-8'}],
  ['/sandbox.css',{path:'/sandbox.css',type:'text/css; charset=utf-8'}],
]);

export async function publicShowcase(request,env,authenticate,visibility=ROOM_VISIBILITY){
  const url=new URL(request.url),asset=assets.get(url.pathname);
  if(!asset)return null;
  // Origin, lifetime and method are checked by the caller before this dispatch.
  const upstream=await env.ASSETS.fetch(new Request(new URL(asset.path,request.url),{method:request.method,redirect:'manual'}));
  if(upstream.status!==200||upstream.redirected)return new Response(request.method==='HEAD'?null:'Showcase temporarily unavailable',{
    status:503,headers:{'Cache-Control':'no-store','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'",'X-Content-Type-Options':'nosniff'},
  });
  let body=upstream.body;
  let csp="default-src 'none'; style-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'";
  if(asset.type.startsWith('text/html')){
    let auth={},unknown=false;
    // Local session state only: guests need no configured provider or network call.
    if(/(?:^|;\s*)__Host-dt_session[._=]/.test(request.headers.get('Cookie')||'')){
      try{auth=await authenticate(request,env);unknown=!!auth.response;}catch{unknown=true;}
    }
    const signedIn=!!auth.user&&!unknown;
    const resource=url.searchParams.get('experiment');
    const target=experiments.get(resource)||'/';
    const login='/auth/login?returnTo='+encodeURIComponent(target);
    const controls=signedIn
      ? '<span role="status">Signed in</span><form method="post" action="/auth/logout"><button class="button" type="submit">Sign out</button></form>'
      : '<a class="button" href="'+login+'">'+(unknown?'Sign in again':'Sign in')+'</a>';
    let message=unknown?'We could not check your session. You can still explore this guide, or sign in again.':'';
    if(experiments.has(resource)&&roomVisibility(resource,visibility)!=='public'&&!unknown){
      if(!signedIn)message='Sign in to enter this private experiment. Creating an account does not grant an invitation.';
      else if(auth.user.email_verified!==true)message='Your account is signed in, but your email is not verified. Follow your provider’s verification instructions, then sign out and sign in again. An invitation is still required.';
      else if(!permits(auth.policy||{},resource,auth.user))message='You are signed in, but this account is not invited to that experiment. Ask the person who shared it for access, or sign out and use your invited account.';
    }
    let html=await upstream.text();
    html=html.replace(/<p class="access-note" data-room-access="([a-z-]+)">[^<]*<\/p>/g,(_,name)=>'<p class="access-note" data-room-access="'+name+'">'+roomAccessLabel(name,visibility)+'</p>');
    html=html.replace(/<div data-briar-session>[\s\S]*?<\/div>/,'<div data-briar-session>'+controls+'</div>');
    html=html.replace('<div id="briar-access-message"></div>',message?'<section class="access-guide" role="status"><p>'+message+'</p></section>':'');
    html=html.replace(/<a class="button" data-briar-signup[^>]*>[^<]*<\/a>/,signedIn?'<p>You are signed in. Choose an experiment above.</p>':'<a class="button" href="'+login+'">Sign in or create an account</a>');
    if(signedIn){html=watchHTML(html);csp=watchCSP(csp.replace("form-action 'none'","form-action 'self'")+"; connect-src 'self'");}
    body=html;
  }
  return new Response(request.method==='HEAD'?null:body,{headers:{
    'Content-Type':asset.type,
    'Cache-Control':'no-store',
    'X-Content-Type-Options':'nosniff',
    'Referrer-Policy':'no-referrer',
    'Content-Security-Policy':csp,
    'Vary':'Cookie',
    'Permissions-Policy':'camera=(), microphone=(), geolocation=()',
  }});
}
