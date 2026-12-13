import {ORIGIN, SESSION, cookieContext, createClient} from '../cloudflare/digitaltwins-auth.mjs';

export const env = {AUTH0_DOMAIN:'briar.uk.auth0.com', AUTH0_CLIENT_ID:'synthetic-client-0001',
  AUTH0_CLIENT_SECRET:'synthetic-test-secret-only', AUTH0_SESSION_SECRET:'ab'.repeat(32), BRIAR_LOGOUT_SECRET:'cd'.repeat(32),
  DIGITALTWINS_ACCESS:JSON.stringify(Object.fromEntries(['alsoldroom','alsnewroom','ambient-room'].map(name=>[name,
    {visibility:'private',subjects:[],emails:['viewer@example.invalid',...Array.from({length:6},(_,i)=>'viewer'+i+'@example.invalid')]}])))};

export async function sessionCookie(user={sub:'google-oauth2|viewer',email_verified:true,email:'viewer@example.invalid'}, age=0) {
  const {stateStore}=createClient(env);
  const context=cookieContext(new Request(ORIGIN));
  await stateStore.set(SESSION,{user,domain:env.AUTH0_DOMAIN,tokenSets:[],
    internal:{sid:'synthetic-session',createdAt:Math.floor(Date.now()/1000)-age}},false,context);
  return context.setCookies.map(c=>c.split(';')[0]).join('; ');
}
