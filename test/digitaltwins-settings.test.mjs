import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtemp,writeFile,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {digitaltwinsSettings} from '../scripts/digitaltwins-settings.mjs';
import {makeHandler} from '../cloudflare/digitaltwins-worker.mjs';
import {ROOM_VISIBILITY} from '../cloudflare/room-visibility.mjs';

const settings = {AUTH0_DOMAIN:'briar.uk.auth0.com',AUTH0_CLIENT_ID:'synthetic-client-0001',
  DIGITALTWINS_ACCESS:{'ambient-room':{visibility:'private',subjects:[],emails:Array.from({length:7},(_,i)=>'viewer'+i+'@example.invalid')}},
  DIGITALTWINS_STOP_AT:new Date(Date.now()+3600000).toISOString()};

for(const roomMode of [true,false])test('generated '+(roomMode?'room':'tall-lamp')+' preserves private state and runtime applies public demo state with valid account slot',async()=>{
 const root=fileURLToPath(new URL('../',import.meta.url));
 const temporary=await mkdtemp(join(tmpdir(),'briar-footer-test-'));let stage;
 try{
  const input=join(temporary,'settings.json');
  await writeFile(input,JSON.stringify(settings),{mode:0o600});
  const output=JSON.parse(execFileSync(process.execPath,['scripts/build-cloudflare-preview.mjs',input,...(roomMode?['--room']:[]),'--digitaltwins'],{cwd:root,encoding:'utf8'}));
  stage=dirname(output.manifest);
  assert.ok(resolve(stage).startsWith(resolve(root,'artifacts')+'/cloudflare-preview-'));
  const html=await readFile(join(stage,'assets/room3d.html'),'utf8');
  const footer=html.match(/<footer>([\s\S]*?)<\/footer>/)[1];
  assert.match(footer,/<\/p><div data-briar-room-session>/);
  assert.match(footer,/>Sign in<\/a>/);
  assert.doesNotMatch(footer,/>Signed in|>Sign out/);
  assert.ok(html.includes('<meta name="ambient-live" content="'+(roomMode?'room':'tall')+'">'));
  assert.match(html,/PRIVATE PREVIEW · NO HOME CONTROL/);
  const env={...settings,ASSETS:{fetch:async()=>new Response(html,{headers:{'Content-Type':'text/html'}})}};
  const request=new Request('https://sandbox.briar.codes/rooms/alex/');
  const publicResponse=await makeHandler({authenticate:async()=>({})})(request,env);
  assert.equal(publicResponse.status,200);
  const publicHTML=await publicResponse.text();
  assert.match(publicHTML,/<meta name="ambient-live" content="demo">/);
  assert.match(publicHTML,/DEMO HOUSEHOLD STATE · NOT LIVE HOME DATA/);
  assert.doesNotMatch(publicHTML,/LIVE OBSERVATION · READ ONLY|PRIVATE PREVIEW/);
  assert.doesNotMatch(publicHTML,/TALL LAMP LIVE|The tall lamp follows Home Assistant|The tall lamp’s reported state is observed|live observation page|Home Assistant preset/);
  const privateResponse=await makeHandler({visibility:{...ROOM_VISIBILITY,'ambient-room':'private'},authenticate:async()=>({user:{sub:'synthetic',email:'viewer0@example.invalid',email_verified:true},expiresAt:Date.now()+60_000,policy:settings.DIGITALTWINS_ACCESS})})(request,env);
  assert.equal(privateResponse.status,200);
  const privateHTML=await privateResponse.text();
  assert.ok(privateHTML.includes('<meta name="ambient-live" content="'+(roomMode?'room':'tall')+'">'));
  assert.match(privateHTML,/PRIVATE PREVIEW · NO HOME CONTROL/);
  assert.match(privateHTML,roomMode?/LIVE OBSERVATION · READ ONLY/:/TALL LAMP LIVE · OTHER CONTROLS SIMULATED/);
  assert.doesNotMatch(privateHTML,/PUBLIC ROOM|DEMO HOUSEHOLD STATE/);
  assert.doesNotMatch(footer,/<p>[^]*?<form[^]*?<\/p>/);
  assert.match(footer,/Hans Scharler/);assert.match(footer,/Source \(GPLv3\+\)/);
  const manifest=JSON.parse(await readFile(output.manifest,'utf8'));
  for(const name of ['room-visibility.mjs','public-room-ui.mjs'])assert.match(manifest.files[name],/^[a-f0-9]{64}$/);
  const css=await readFile(join(stage,'assets/room3d.css'),'utf8');
  assert.match(css,/footer\{flex-wrap:wrap;gap:1rem\}/);
  assert.match(css,/\.briar-session-controls button:hover\{background:#f2d3ab;color:#181c22\}/);
 }finally{
  await rm(temporary,{recursive:true});
  if(stage&&resolve(stage).startsWith(resolve(root,'artifacts')+'/cloudflare-preview-'))await rm(stage,{recursive:true});
 }
});

test('documented non-secret build settings produce the intended route and vars',()=>{
  const config=digitaltwinsSettings(settings);
  assert.equal(config.name,'digitaltwins-ambient');
  assert.ok(config.main.endsWith('/cloudflare/digitaltwins-worker.mjs'));
  assert.deepEqual(config.routes,[{pattern:'sandbox.briar.codes',custom_domain:true}]);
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
