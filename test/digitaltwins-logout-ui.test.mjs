import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {LOGOUT_SCRIPT} from '../cloudflare/site-session-ui.mjs';

function fixture(origin,{ok=true,destination,error=false}={}) {
  const events={},requests=[],destinations=[],messages=[];
  const form={tagName:'FORM',method:'post',action:origin+'/auth/logout',
    querySelector:()=>messages[0],append:value=>messages.push(value)};
  const document={addEventListener:(name,fn)=>events[name]=fn,
    createElement:()=>({setAttribute(){},textContent:''})};
  const fetch=async(url,options)=>{
    requests.push({url,options:JSON.parse(JSON.stringify(options))});
    if(error)throw Error('Network failed');
    return {ok,json:async()=>({location:destination??(origin==='https://briar.codes'?'https://digitaltwins.briar.codes':'https://briar.codes')+'/auth/logout/prepare?ticket=synthetic'})};
  };
  vm.runInNewContext(LOGOUT_SCRIPT,{document,fetch,URL,location:{origin,replace:url=>destinations.push(url)}});
  let prevented=0;
  const submit=(target=form)=>events.submit({target,preventDefault:()=>prevented++});
  return {form,requests,destinations,messages,submit,prevented:()=>prevented};
}

test('logout uses a same-origin CORS POST, then a separate validated navigation',async()=>{
  for(const origin of ['https://briar.codes','https://digitaltwins.briar.codes']){
    const f=fixture(origin);await f.submit();
    assert.equal(f.prevented(),1);assert.equal(f.requests.length,1);
    assert.deepEqual(f.requests[0],{url:'/auth/logout',options:{method:'POST',mode:'cors',credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}}});
    assert.equal(f.destinations.length,1);assert.equal(f.messages.length,0);
    await f.submit();assert.equal(f.requests.length,1);
  }
});
test('failed logout stays on the page, reports failure and permits an explicit retry',async()=>{
  for(const options of [{ok:false},{error:true},{destination:'https://evil.invalid/auth/logout/prepare'},{destination:'https://digitaltwins.briar.codes/auth/logout/finish'},{destination:'https://user@digitaltwins.briar.codes/auth/logout/prepare'}]){
    const f=fixture('https://briar.codes',options);await f.submit();
    assert.equal(f.destinations.length,0);assert.match(f.messages[0].textContent,/could not complete/);
    await f.submit();assert.equal(f.requests.length,2);assert.equal(f.messages.length,1);
  }
});
test('non-logout forms are never intercepted',async()=>{
  const f=fixture('https://briar.codes');
  for(const changes of [{tagName:'DIV'},{method:'get'},{action:'https://evil.invalid/auth/logout'},{action:'https://briar.codes/another-form'}])
    await f.submit({...f.form,...changes});
  assert.equal(f.prevented(),0);assert.equal(f.requests.length,0);
});
