// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// These are the entire public surface, not a prefix or an ASSETS fallback.
const assets=new Map([
  ['/',{path:'/sandbox.html',type:'text/html; charset=utf-8'}],
  ['/index.html',{path:'/sandbox.html',type:'text/html; charset=utf-8'}],
  ['/sandbox.css',{path:'/sandbox.css',type:'text/css; charset=utf-8'}],
]);

export async function publicShowcase(request,env){
  const asset=assets.get(new URL(request.url).pathname);
  if(!asset)return null;
  // Origin, lifetime and method are checked by the caller before this dispatch.
  const upstream=await env.ASSETS.fetch(new Request(new URL(asset.path,request.url),{method:request.method,redirect:'manual'}));
  if(upstream.status!==200||upstream.redirected)return new Response(request.method==='HEAD'?null:'Showcase temporarily unavailable',{
    status:503,headers:{'Cache-Control':'no-store','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'",'X-Content-Type-Options':'nosniff'},
  });
  return new Response(request.method==='HEAD'?null:upstream.body,{headers:{
    'Content-Type':asset.type,
    'Cache-Control':'no-store',
    'X-Content-Type-Options':'nosniff',
    'Referrer-Policy':'no-referrer',
    'Content-Security-Policy':"default-src 'none'; style-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
    'Permissions-Policy':'camera=(), microphone=(), geolocation=()',
  }});
}
