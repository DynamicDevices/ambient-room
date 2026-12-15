// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Dynamic Devices Ltd
// Assisted-by: Briar. Event-driven session updates; no polling.
export const WATCH_SCRIPT = "(()=>{const leave=()=>location.replace(location.origin==='https://briar.codes'?'/?signedout=1':'/auth/account?signedout=1');try{new BroadcastChannel('briar-session').addEventListener('message',e=>{if(e.data?.type==='signed-out')leave();});}catch{}const check=async()=>{if(document.visibilityState!=='visible')return;try{const r=await fetch('/auth/session',{credentials:'same-origin',cache:'no-store',redirect:'error'});if(r.ok&&(await r.json()).authenticated===false)leave();}catch{}};addEventListener('focus',check);addEventListener('pageshow',check);document.addEventListener('visibilitychange',check);})();";
const hash = async text => 'sha256-'+btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text)))));
export const WATCH_HASH = await hash(WATCH_SCRIPT);
export const WATCH_TAG = '<script>'+WATCH_SCRIPT+'</script>';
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
