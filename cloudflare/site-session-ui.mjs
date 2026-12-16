// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Dynamic Devices Ltd
// Assisted-by: Briar. Event-driven session updates; no polling.
// Native forms inherit no-referrer and may send Origin: null. A CORS-mode
// same-origin POST preserves both the exact Origin and referrer privacy.
export const LOGOUT_SCRIPT = `(()=>{
  let pending=false;
  document.addEventListener('submit',async event=>{
    const form=event.target;
    if(form?.tagName!=='FORM'||form.method.toLowerCase()!=='post'||form.action!==location.origin+'/auth/logout')return;
    event.preventDefault();
    if(pending)return;
    pending=true;
    try{
      const response=await fetch('/auth/logout',{method:'POST',mode:'cors',credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}});
      if(!response.ok)throw Error('Logout failed');
      const next=new URL((await response.json()).location);
      const other=location.origin==='https://briar.codes'?'https://sandbox.briar.codes':'https://briar.codes';
      if(next.origin!==other||next.pathname!=='/auth/logout/prepare'||next.username||next.password)throw Error('Invalid logout destination');
      location.replace(next.href);
    }catch{
      pending=false;
      let status=form.querySelector('[data-briar-logout-status]');
      if(!status){status=document.createElement('p');status.setAttribute('data-briar-logout-status','');status.setAttribute('role','alert');form.append(status);}
      status.textContent='Sign-out could not complete. Please try again.';
    }
  });
})();`;
export const WATCH_SCRIPT = LOGOUT_SCRIPT + "(()=>{const leave=()=>location.replace('/?signedout=1');try{new BroadcastChannel('briar-session').addEventListener('message',e=>{if(e.data?.type==='signed-out')leave();});}catch{}const check=async()=>{if(document.visibilityState!=='visible')return;try{const r=await fetch('/auth/session',{credentials:'same-origin',cache:'no-store',redirect:'error'});if(r.ok&&(await r.json()).authenticated===false)leave();}catch{}};addEventListener('focus',check);addEventListener('pageshow',check);document.addEventListener('visibilitychange',check);})();";
const hash = async text => 'sha256-'+btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text)))));
export const WATCH_HASH = await hash(WATCH_SCRIPT);
export const WATCH_TAG = '<script>'+WATCH_SCRIPT+'</script>';
// Public scenes stay on the selected room when account state changes.
export const PUBLIC_WATCH_SCRIPT = WATCH_SCRIPT.replace("location.replace('/?signedout=1')", 'location.reload()');
export const PUBLIC_WATCH_HASH = await hash(PUBLIC_WATCH_SCRIPT);
export function publicWatchHTML(html) {
  const tag='<script>'+PUBLIC_WATCH_SCRIPT+'</script>';
  return html.includes(tag)?html:html.includes('</body>')?html.replace('</body>',tag+'</body>'):html+tag;
}
export function publicWatchCSP(csp) {
  return watchCSP(csp.replaceAll(" '"+WATCH_HASH+"'", '')).replace(WATCH_HASH, PUBLIC_WATCH_HASH);
}
export const ACCOUNT_CSS = ".briar-account-actions{display:flex;flex-wrap:wrap;align-items:center;gap:.75rem;margin:1.25rem 0}.briar-account-actions a,.briar-account-actions button{display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;min-height:44px;min-width:44px;max-width:100%;padding:.65rem 1rem;border:1px solid #294c48;border-radius:.5rem;background:#294c48;color:#fff;font:inherit;font-weight:650;line-height:1.4;text-align:center;text-decoration:none;cursor:pointer}.briar-account-actions form{margin:0}.briar-account-actions button{background:#fff;color:#294c48}.briar-account-actions a:hover,.briar-account-actions button:hover{filter:brightness(.9)}.briar-account-actions a:focus-visible,.briar-account-actions button:focus-visible{outline:3px solid #294c48;outline-offset:3px}";
export const ACCOUNT_STYLE_HASH = await hash(ACCOUNT_CSS);
export function watchHTML(html) {
  return html.includes(WATCH_TAG)?html:html.includes('</body>')?html.replace('</body>',WATCH_TAG+'</body>'):html+WATCH_TAG;
}
export function watchCSP(csp) {
  if(typeof csp!=='string')throw Error('Missing page policy');
  return /(?:^|;)\s*script-src\s/.test(csp)
    ? csp.replace(/((?:^|;)\s*script-src[^;]*)/,"$1 '"+WATCH_HASH+"'")
    : csp+"; script-src '"+WATCH_HASH+"'";
}
export async function logoutTransition(location) {
  const script="try{new BroadcastChannel('briar-session').postMessage({type:'signed-out'});}catch{}location.replace("+JSON.stringify(location).replaceAll('<','\\u003c')+");";
  const safe=location.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;');
  return {
    html:'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Signing out of Briar</title><body><p>Finishing sign out…</p><p><a href="'+safe+'">Continue signing out</a></p><script>'+script+'</script></body></html>',
    csp:"default-src 'none'; script-src '"+await hash(script)+"'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
  };
}
