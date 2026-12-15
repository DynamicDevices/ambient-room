import test from 'node:test';
import assert from 'node:assert/strict';
import {digitaltwinsSettings} from '../scripts/digitaltwins-settings.mjs';

const settings = {AUTH0_DOMAIN:'briar.uk.auth0.com',AUTH0_CLIENT_ID:'synthetic-client-0001',
  DIGITALTWINS_ACCESS:{'ambient-room':{visibility:'private',subjects:[],emails:Array.from({length:7},(_,i)=>'viewer'+i+'@example.invalid')}},
  DIGITALTWINS_STOP_AT:new Date(Date.now()+3600000).toISOString()};

test('documented non-secret build settings produce the intended route and vars',()=>{
  const config=digitaltwinsSettings(settings);
  assert.equal(config.name,'digitaltwins-ambient');
  assert.ok(config.main.endsWith('/cloudflare/digitaltwins-worker.mjs'));
  assert.deepEqual(config.routes,[{pattern:'digitaltwins.briar.codes',custom_domain:true}]);
  assert.deepEqual(config.vars,{...settings,DIGITALTWINS_ACCESS:JSON.stringify(settings.DIGITALTWINS_ACCESS)});
  const supplied={...settings,AUTH0_CLIENT_SECRET:'fixture-secret',AUTH0_SESSION_SECRET:'ab'.repeat(32),LAMP_PUBLISH_KEY:'fixture-key'};
  const packaged=JSON.stringify(digitaltwinsSettings(supplied));
  for (const secret of ['fixture-secret','fixture-key','ab'.repeat(32)]) assert.ok(!packaged.includes(secret));
  assert.deepEqual(digitaltwinsSettings({...settings,DIGITALTWINS_ACCESS:JSON.stringify(settings.DIGITALTWINS_ACCESS)}),config);
});

test('missing build inputs fail before packaging',()=>{
  for (const key of Object.keys(settings)) {
    const input={...settings};delete input[key];assert.throws(()=>digitaltwinsSettings(input));
  }
  for (const policy of [null,{},'{}',[],{ambient:{visibility:'private',subjects:[]}}]) assert.throws(()=>digitaltwinsSettings({...settings,DIGITALTWINS_ACCESS:policy}));
  assert.throws(()=>digitaltwinsSettings({...settings,DIGITALTWINS_STOP_AT:'invalid'}));
  for(const stop of ['2000-01-01T00:00:00Z','12/14/2099', '2099-02-30T00:00:00Z'])assert.throws(()=>digitaltwinsSettings({...settings,DIGITALTWINS_STOP_AT:stop}));
});

test('ongoing operation is explicit and cannot silently extend a trial',()=>{
 const ongoing={...settings,DIGITALTWINS_LIFETIME:'ongoing'};delete ongoing.DIGITALTWINS_STOP_AT;
 const config=digitaltwinsSettings(ongoing);
 assert.equal(config.vars.DIGITALTWINS_LIFETIME,'ongoing');
 assert.equal(config.vars.DIGITALTWINS_STOP_AT,undefined);
 assert.throws(()=>digitaltwinsSettings({...settings,DIGITALTWINS_LIFETIME:'ongoing'}));
 assert.throws(()=>digitaltwinsSettings({...settings,DIGITALTWINS_LIFETIME:'unknown'}));
});
