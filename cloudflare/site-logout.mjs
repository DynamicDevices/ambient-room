// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. Browser-bound logout coordination, not identity federation.
export const SITES = ['https://briar.codes', 'https://digitaltwins.briar.codes'];
const INTENT = '__Host-briar_logout_intent', CHALLENGE = '__Host-briar_logout_challenge';
const encoder = new TextEncoder();
const encode = bytes => btoa(String.fromCharCode(...bytes)).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
const decode = value => {
  if (!/^[A-Za-z0-9_-]+$/.test(value)) throw Error('Invalid ticket');
  return Uint8Array.from(atob(value.replaceAll('-','+').replaceAll('_','/')),c=>c.charCodeAt(0));
};
const nonce = () => encode(crypto.getRandomValues(new Uint8Array(24)));
async function key(secret) {
  if (!/^[a-f0-9]{64}$/.test(secret || '')) throw Error('Logout is not configured');
  return crypto.subtle.importKey('raw',Uint8Array.from(secret.match(/../g),x=>parseInt(x,16)),{name:'HMAC',hash:'SHA-256'},false,['sign','verify']);
}
async function sign(value,secret) {
  const payload=encode(encoder.encode(JSON.stringify(value)));
  return payload+'.'+encode(new Uint8Array(await crypto.subtle.sign('HMAC',await key(secret),encoder.encode(payload))));
}
async function verify(ticket,secret,now) {
  if(typeof ticket!=='string'||ticket.length>4096)throw Error('Invalid ticket');
  const parts=ticket.split('.');
  if(parts.length!==2||!await crypto.subtle.verify('HMAC',await key(secret),decode(parts[1]),encoder.encode(parts[0])))throw Error('Invalid ticket');
  const value=JSON.parse(new TextDecoder().decode(decode(parts[0])));
  // Permit up to 30 seconds of issuer clock lead; never extend ticket expiry.
  if(value.v!==1||!Number.isSafeInteger(value.exp)||value.exp<now||value.exp>now+90)throw Error('Expired ticket');
  return value;
}
function cookie(request,name) {
  const matches=(request.headers.get('Cookie')||'').split(';').map(x=>x.trim()).filter(x=>x.startsWith(name+'='));
  if(matches.length>1)throw Error('Duplicate logout cookie');
  return matches[0]?.slice(name.length+1);
}
const setCookie=(name,value,age=60)=>name+'='+value+'; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age='+age;
async function sessionBinding(identity) {
  if(typeof identity!=='string'||identity.length>131072)throw Error('Invalid session identity');
  return encode(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(identity))));
}

const redirect=(location,cookies=[],clearSession=false)=>({status:303,location,cookies,clearSession});
const next=(origin,phase,ticket)=>origin+'/auth/logout/'+phase+'?ticket='+encodeURIComponent(ticket);

// Each receiving host requires its own signed, HttpOnly transaction cookie.
// Consuming that cookie prevents a copied finish URL signing out a later session.
// A session fingerprint also rejects account/session changes during the handshake.
export async function logoutStep(request,{origin,secret,sessionIdentity='',providerLogoutURL,now=Math.floor(Date.now()/1000)}) {
  const url=new URL(request.url);
  if(!SITES.includes(origin)||url.origin!==origin)throw Error('Invalid origin');
  const other=SITES.find(site=>site!==origin);
  const binding=await sessionBinding(sessionIdentity);
  if(url.pathname==='/auth/logout') {
    if(request.method!=='POST'||request.headers.get('Origin')!==origin)throw Error('Same-origin POST required');
    const intent={v:1,exp:now+60,id:nonce(),from:origin,to:other,binding};
    const stored=await sign(intent,secret);
    const start=await sign({...intent,binding:undefined,phase:'prepare'},secret);
    return redirect(next(other,'prepare',start),[setCookie(INTENT,stored)]);
  }
  if(request.method!=='GET')throw Error('GET required');
  const ticket=await verify(url.searchParams.get('ticket'),secret,now);
  if(url.pathname==='/auth/logout/prepare') {
    if(ticket.phase!=='prepare'||ticket.to!==origin||ticket.from!==other)throw Error('Invalid route');
    const challenge={...ticket,phase:'authorize',nonce:nonce(),binding};
    const stored=await sign(challenge,secret);
    return redirect(next(other,'authorize',stored),[setCookie(CHALLENGE,stored)]);
  }
  if(url.pathname==='/auth/logout/authorize') {
    const intent=await verify(cookie(request,INTENT),secret,now);
    if(ticket.phase!=='authorize'||ticket.from!==origin||ticket.to!==other||
      intent.from!==origin||intent.to!==other||intent.id!==ticket.id||intent.binding!==binding)throw Error('Invalid intent');
    const finish=await sign({...ticket,phase:'finish'},secret);
    return redirect(next(other,'finish',finish),[setCookie(INTENT,'',0)],true);
  }
  if(url.pathname==='/auth/logout/finish') {
    const challenge=await verify(cookie(request,CHALLENGE),secret,now);
    if(ticket.phase!=='finish'||ticket.to!==origin||ticket.from!==other||
      challenge.id!==ticket.id||challenge.nonce!==ticket.nonce||challenge.binding!==binding||
      ticket.binding!==binding)throw Error('Invalid challenge');
    const provider=new URL(providerLogoutURL);
    if(provider.origin!=='https://briar.uk.auth0.com'||provider.pathname!=='/v2/logout')throw Error('Invalid provider');
    return redirect(provider.href,[setCookie(CHALLENGE,'',0)],true);
  }
  throw Error('Unknown logout route');
}
