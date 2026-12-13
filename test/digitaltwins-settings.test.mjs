import test from 'node:test';
import assert from 'node:assert/strict';
import {digitaltwinsSettings} from '../scripts/digitaltwins-settings.mjs';

const settings = {AUTH0_DOMAIN:'briar.uk.auth0.com',AUTH0_CLIENT_ID:'synthetic-client-0001',
  DIGITALTWINS_ACCESS:{'ambient-room':{visibility:'private',subjects:['auth0|fixture']}},
  DIGITALTWINS_STOP_AT:new Date(Date.now()+3600000).toISOString()};

test('documented non-secret build settings produce the intended route and vars',()=>{
  const config=digitaltwinsSettings(settings);
  assert.equal(config.name,'digitaltwins-ambient');
  assert.ok(config.main.endsWith('/cloudflare/digitaltwins-worker.mjs'));
  assert.deepEqual(config.routes,[{pattern:'digitaltwins.briar.codes',custom_domain:true}]);
  assert.deepEqual(config.vars,settings);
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
