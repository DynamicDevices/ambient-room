import {ORIGIN, SESSION, cookieContext, createClient} from '../cloudflare/digitaltwins-auth.mjs';

export const env = {AUTH0_DOMAIN:'briar.uk.auth0.com', AUTH0_CLIENT_ID:'synthetic-client-0001',
  AUTH0_CLIENT_SECRET:'synthetic-test-secret-only', AUTH0_SESSION_SECRET:'ab'.repeat(32), BRIAR_LOGOUT_SECRET:'cd'.repeat(32),
  DIGITALTWINS_ACCESS:JSON.stringify({alsoldroom:{visibility:'private',subjects:['google-oauth2|viewer',...Array.from({length:6},(_,i)=>'auth0|fixture-'+i)]},
    alsnewroom:{visibility:'private',subjects:Array.from({length:7},(_,i)=>'auth0|fixture-'+i)}})};

export async function sessionCookie(user={sub:'google-oauth2|viewer',email_verified:true}, age=0) {
  const {stateStore}=createClient(env);
  const context=cookieContext(new Request(ORIGIN));
  await stateStore.set(SESSION,{user,domain:env.AUTH0_DOMAIN,tokenSets:[],
    internal:{sid:'synthetic-session',createdAt:Math.floor(Date.now()/1000)-age}},false,context);
  return context.setCookies.map(c=>c.split(';')[0]).join('; ');
}
