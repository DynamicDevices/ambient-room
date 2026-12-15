import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import {WATCH_SCRIPT,WATCH_TAG,WATCH_HASH,watchHTML,watchCSP,logoutTransition} from '../cloudflare/site-session-ui.mjs';
test('an open room tab leaves its stream on logout and when focus finds an expired session',async()=>{
  for(const origin of ['https://briar.codes','https://sandbox.briar.codes']){
    const events={},destinations=[];let receive;
    const context={location:{origin,replace:url=>destinations.push(url)},
      BroadcastChannel:class{addEventListener(name,fn){receive=fn;}},
      document:{visibilityState:'visible',addEventListener:(name,fn)=>events[name]=fn},
      addEventListener:(name,fn)=>events[name]=fn,
      fetch:async()=>({ok:true,json:async()=>({authenticated:false})})};
    vm.runInNewContext(WATCH_SCRIPT,context);
    receive({data:{type:'signed-out'}});assert.equal(destinations.length,1);
    assert.equal(destinations[0],'/?signedout=1');
    await events.focus();assert.equal(destinations.length,2);assert.equal(destinations[1],'/?signedout=1');
    context.document.visibilityState='hidden';await events.visibilitychange();assert.equal(destinations.length,2);
  }
});
test('session watcher preserves page content and has an exact script hash',()=>{
  const html='<html><body>Original scene</body></html>';
  assert.equal(watchHTML(html).replace(WATCH_TAG,''),html);
  assert.equal(watchHTML(watchHTML(html)),watchHTML(html));
  assert.equal(WATCH_HASH,'sha256-'+createHash('sha256').update(WATCH_SCRIPT).digest('base64'));
  assert.ok(watchCSP("default-src 'none'; script-src 'self'").includes("'"+WATCH_HASH+"'"));
});
test('logout transition notifies local tabs before continuing and permits only its exact script',async()=>{
  const url='https://briar.codes/auth/logout/finish?ticket=synthetic';
  const page=await logoutTransition(url);
  const script=page.html.match(/<script>([\s\S]*?)<\/script>/)[1],actions=[];
  vm.runInNewContext(script,{BroadcastChannel:class{postMessage(value){actions.push(value.type);}},location:{replace:value=>actions.push(value)}});
  assert.deepEqual(actions,['signed-out',url]);
  assert.ok(page.csp.includes("'sha256-"+createHash('sha256').update(script).digest('base64')+"'"));
  assert.doesNotMatch(page.csp,/unsafe-inline|https:/);
});
