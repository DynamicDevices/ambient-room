// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite synthetic browser check: no credentials, home connection or user profile.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,mkdtemp,rm,mkdir,writeFile,rename,lstat} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import {connectCapturePipe} from './capture-cdp.mjs';
import {LIVE_ROOM_CHANNELS,roomSource} from '../public/room-contract.js';
import {ROOM_LOOP_SECONDS,ROOM_LOOP_FPS} from '../public/room-animation.js';

let resumeLighting;
for(let index=2;index<process.argv.length;index++){
  const argument=process.argv[index];
  if(argument==='--resume-lighting'){
    if(resumeLighting||!/^lighting-proof-[A-Za-z0-9]+$/.test(process.argv[index+1]??''))throw new Error('One existing lighting directory basename required');
    resumeLighting=process.argv[++index];
  }else if(!['--production','--motion-proof','--lighting-proof','--lighting-only','--native-gpu','--loop-proof'].includes(argument))throw new Error('Unsupported capture argument');
}
const production=process.argv.includes('--production');
const motionProof=process.argv.includes('--motion-proof');
const lightingProof=process.argv.includes('--lighting-proof');
const lightingOnly=process.argv.includes('--lighting-only');
const nativeGPU=process.argv.includes('--native-gpu');
const loopProof=process.argv.includes('--loop-proof');
if(loopProof&&lightingOnly)throw new Error('Loop proof requires current-scene fixtures');
if(lightingOnly&&(!lightingProof||motionProof))throw new Error('Lighting-only requires lighting proof and excludes motion recapture');
if(resumeLighting&&!lightingOnly)throw new Error('Resume requires lighting-only mode');
if((motionProof||lightingProof||loopProof)&&!production)throw new Error('Motion/lighting proof requires the production capture profile');
const captureWidth=production?1920:640,captureHeight=production?1080:360;
const artifactDirectory=new URL(production?'../artifacts/full-room-production/':'../artifacts/',import.meta.url);

const assets=new Map();
for(const name of ['room3d.html','room3d.css','room3d.bundle.js'])assets.set('/'+name,await readFile(new URL('../public/'+name,import.meta.url)));
const sceneSha256=createHash('sha256').update(assets.get('/room3d.bundle.js')).digest('hex');
assets.set('/room3d.html',Buffer.from(assets.get('/room3d.html').toString().replace('<head>','<head><meta name="ambient-live" content="room">')));
const server=createServer((request,response)=>{
  const path=new URL(request.url,'http://127.0.0.1').pathname;
  const body=assets.get(path);
  response.writeHead(body?200:404,{'Content-Type':path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':'text/html'});
  response.end(body??'Not found');
});
server.listen(0,'127.0.0.1');await once(server,'listening');
const profile=await mkdtemp(join(tmpdir(),'ambient-observation-'));
const browser=spawn('/usr/bin/brave-browser',[
  '--headless=new','--no-first-run','--no-default-browser-check',
  '--disable-background-networking','--disable-sync','--disable-extensions',
  '--disable-dev-shm-usage','--use-gl=angle',`--use-angle=${nativeGPU?'gl':'swiftshader-webgl'}`,
  '--remote-debugging-pipe','--window-size=1280,900',`--user-data-dir=${profile}`,'about:blank',
],{detached:true,stdio:['ignore','ignore','ignore','pipe','pipe']});
const stop=signal=>{try{process.kill(-browser.pid,signal);}catch(error){if(error.code!=='ESRCH')throw error;}};
const deadline=setTimeout(()=>stop('SIGKILL'),production?180000:60000);
const cdp=connectCapturePipe(browser);
try{
  const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
  await cdp('Page.enable',{},sessionId);
  await cdp('Emulation.setDeviceMetricsOverride',{width:1600,height:1100,deviceScaleFactor:1,mobile:false},sessionId);
  await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.fixtureErrors=[];
    addEventListener('error',event=>fixtureErrors.push(event.message));
    addEventListener('unhandledrejection',event=>fixtureErrors.push(String(event.reason)));
    window.WebSocket=class {
      constructor(url){if(!url.endsWith('/api/live/room'))throw Error('Unexpected socket');window.fixtureSocket=this;}
      close(){}
    };
    window.fixtureReady=new Promise((resolve,reject)=>{
      addEventListener('error',event=>reject(Error(event.message)),{once:true});
      addEventListener('unhandledrejection',event=>reject(Error(String(event.reason))),{once:true});
      const observer=new MutationObserver(()=>{
        if(document.querySelector('#scene-status')?.textContent==='Your room · 3D prototype'||document.documentElement.dataset.panorama==='ready'){
          observer.disconnect();resolve(true);
        }
      });observer.observe(document,{subtree:true,childList:true,characterData:true});
    });
  `},sessionId);
  const evaluate=async expression=>{
    const reply=await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true},sessionId);
    if(reply.exceptionDetails)throw Error(reply.exceptionDetails.text);
    return reply.result.value;
  };
  let captureSnapshot;
  if(!lightingOnly){
  await cdp('Page.navigate',{url:`http://127.0.0.1:${server.address().port}/room3d.html`},sessionId);
  await evaluate('fixtureReady');
  const inspect=`({errors:fixtureErrors,small:document.querySelector('#small-lamp strong').textContent,
    tall:document.querySelector('#lamp strong').textContent,note:document.querySelector('#live-room-status').textContent,
    disabled:['small-lamp','lamp','monitor','time','wardrobe-door','panda-presence'].every(id=>document.getElementById(id).disabled)})`;
  const initial=await evaluate(inspect);
  assert.deepEqual(initial.errors,[]);assert.equal(initial.small,'Unknown');assert.equal(initial.disabled,true);
  assert.match(initial.note,/disconnected/);
  let observed=Date.now(),lastSnapshot;
  const send=async overrides=>{
    observed=Math.max(Date.now(),observed+1);
    const records=Object.keys(LIVE_ROOM_CHANNELS).map(channel=>({schema:1,channel,source:roomSource(channel),
      ...(typeof overrides[channel]==='object'?overrides[channel]:{value:overrides[channel]??'unknown'}),
      observed_at:new Date(observed).toISOString(),expires_at:observed+90000}));
    lastSnapshot={schema:1,records};
    await evaluate(`fixtureSocket.onmessage({data:${JSON.stringify(JSON.stringify(lastSnapshot))}})`);
    return evaluate(inspect);
  };
  let state=await send({'lights.small':'on','lights.tall':'off','panda.presence':'present',
    'christmas.mode':'on','wardrobe.door':'closed','scalextric.mode':'off','cheerlights.color':'#00ff80'});
  assert.equal(state.small,'On');assert.equal(state.tall,'Off');assert.deepEqual(state.errors,[]);
  state=await send({'lights.small':'off','lights.tall':'on','riley.presence':'present',
    'christmas.mode':'off','wardrobe.door':'open','scalextric.mode':'on'});
  assert.equal(state.small,'Off');assert.equal(state.tall,'On');assert.deepEqual(state.errors,[]);
  state=await send({'lights.small':'on','lights.tall':'on','lights.ceiling':'on','lights.soldering':'on',
    'monitors.working':'code','monitors.soldering':'printing','outside.time':'day','outside.weather':'rain',
    'printers.a1':{value:'printing',progress:43},'printers.h2c':{value:'paused',progress:68},
    'heating.demand':'on','heating.temperature':{value:20.5,unit:'C'},'panda.presence':'present','riley.presence':'present',
    'christmas.mode':'off','wardrobe.door':'open','scalextric.mode':'off','cheerlights.color':'#00ff80'});
  assert.deepEqual(state.errors,[]);assert.match(state.note,/18\/18 known/);
  captureSnapshot=lastSnapshot;
  assert.equal(await evaluate('document.querySelector("#time").value'),'day');
  await evaluate('document.querySelector("#zoom-in").click()');
  await evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))');
  const screenshot=await cdp('Page.captureScreenshot',{format:'png'},sessionId);
  const artifact=new URL('whole-room-instruments-local.png',artifactDirectory);
  await mkdir(artifactDirectory,{recursive:true});
  await writeFile(artifact,Buffer.from(screenshot.data,'base64'));
  state=await send(Object.fromEntries(Object.keys(LIVE_ROOM_CHANNELS).map(channel=>[channel,'unavailable'])));
  assert.equal(state.small,'Unavailable');assert.deepEqual(state.errors,[]);
  await evaluate('fixtureSocket.onerror()');
  state=await evaluate(inspect);assert.equal(state.small,'Unknown');assert.deepEqual(state.errors,[]);
  assert.match(state.note,/disconnected/);
  }else{
    const prior=JSON.parse(await readFile(new URL('motion-capture.json',artifactDirectory),'utf8'));
    assert.equal(prior.synthetic_fixture,true);assert.equal(prior.scene_sha256,sceneSha256);
    captureSnapshot=prior.cases.find(value=>value.name==='pets')?.active;
    assert.ok(captureSnapshot,'Existing verified synthetic capture inputs required');
  }
  await cdp('Page.navigate',{url:`http://127.0.0.1:${server.address().port}/room3d.html?capture=room${production?'':'&quality=preview'}`},sessionId);
  await evaluate('fixtureReady');
  const graphics=await evaluate(`(()=>{
    const gl=document.querySelector('#room').getContext('webgl2'),extension=gl?.getExtension('WEBGL_debug_renderer_info');
    return {renderer:extension?gl.getParameter(extension.UNMASKED_RENDERER_WEBGL):null};
  })()`);
  const hardware=typeof graphics.renderer==='string'&&!/swiftshader|llvmpipe|lavapipe|software/i.test(graphics.renderer);
  if(nativeGPU&&!hardware)throw Error('Native graphics requested but actual room renderer is not hardware-backed');
  graphics.hardware=hardware;console.log(`Actual room graphics: ${JSON.stringify(graphics)}`);
  const captureTimings=[];
  const capture=async(snapshot,layer=null,linear=false,seconds=1.25)=>{
    // Refresh only synthetic fixture timestamps, never a real HA observation.
    const now=Date.now(),fresh={...snapshot,records:snapshot.records.map(record=>({...record,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
    const start=performance.now(),frame=await evaluate(`__ambientRoomCapture.render(${JSON.stringify(fresh)},${seconds},${JSON.stringify(layer)},${linear})`);
    captureTimings.push(Math.round(performance.now()-start));return frame;
  };
  if(!lightingOnly){
  const sphere=await capture(captureSnapshot);
  assert.equal(sphere.width,captureWidth);assert.equal(sphere.height,captureHeight);assert.match(sphere.png,/^data:image\/png;base64,/);
  await writeFile(new URL('whole-room-sphere-local.png',artifactDirectory),Buffer.from(sphere.png.split(',')[1],'base64'));
  const pet=await capture(captureSnapshot,'panda');
  await writeFile(new URL('whole-room-panda-layer-local.png',artifactDirectory),Buffer.from(pet.png.split(',')[1],'base64'));
  const restored=await capture(captureSnapshot);
  assert.equal(restored.png,sphere.png,'Layer export must restore full-scene materials, shadows and background');
  const absentSnapshot={...captureSnapshot,records:captureSnapshot.records.map(record=>record.channel==='panda.presence'?{...record,value:'absent'}:record)};
  const absent=await capture(absentSnapshot,'panda');
  await writeFile(new URL('whole-room-panda-absent-layer-local.png',artifactDirectory),Buffer.from(absent.png.split(',')[1],'base64'));
  const absentSphere=await capture(absentSnapshot);
  await writeFile(new URL('whole-room-panda-absent-sphere-local.png',artifactDirectory),Buffer.from(absentSphere.png.split(',')[1],'base64'));
  for(const [name,snapshot,layer] of [['reference',captureSnapshot,null],['background',absentSnapshot,null],['panda',captureSnapshot,'panda']]){
    const linear=await capture(snapshot,layer,true);
    assert.equal(linear.format,'linear-premultiplied-rgba16le');assert.equal(linear.width,captureWidth);assert.equal(linear.height,captureHeight);
    const bytes=Buffer.from(linear.rgba16,'base64');assert.equal(bytes.length,captureWidth*captureHeight*4*2);
    await writeFile(new URL(`whole-room-${name}-linear.rgba16`,artifactDirectory),bytes);
  }
  }
  if(motionProof){
    const phases=[0,.5,1,1.5];
    const replace=(snapshot,values)=>({...snapshot,records:snapshot.records.map(record=>{
      const value=values[record.channel];if(value===undefined)return record;
      const next={...record,value};if(record.channel.startsWith('printers.')&&value==='idle')delete next.progress;return next;
    })});
    const cases=[];
    for(const mode of ['pets','race']){
      console.log(`Exporting synthetic full-room ${mode} cohort at1080p, shadows enabled`);
      const active=replace(captureSnapshot,{'christmas.mode':'on','scalextric.mode':mode==='race'?'on':'off','printers.h2c':'printing'});
      const baseline=replace(active,{'panda.presence':'absent','riley.presence':'absent','printers.a1':'idle','printers.h2c':'idle','outside.weather':'clear','heating.demand':'off'});
      const base=await capture(baseline,null,true,0);
      await writeFile(new URL(`motion-${mode}-background.rgba16`,artifactDirectory),Buffer.from(base.rgba16,'base64'));
      for(const [index,seconds] of phases.entries()){
        const frame=await capture(active,null,true,seconds);
        await writeFile(new URL(`motion-${mode}-${index}.rgba16`,artifactDirectory),Buffer.from(frame.rgba16,'base64'));
      }
      cases.push({name:mode,baseline,active});
    }
    await writeFile(new URL('motion-capture.json',artifactDirectory),JSON.stringify({schema:1,synthetic_fixture:true,scene_sha256:sceneSha256,graphics,width:captureWidth,height:captureHeight,exposure:1.05,phases,cases},null,2));
  }
  if(loopProof){
    const replace=(snapshot,values)=>({...snapshot,records:snapshot.records.map(record=>({...record,value:values[record.channel]??record.value}))});
    const pets=replace(captureSnapshot,{'christmas.mode':'on','printers.h2c':'printing'});
    const race=replace(pets,{'scalextric.mode':'on','wardrobe.door':'closed','outside.weather':'storm'});
    const cases=[];
    for(const [name,snapshot]of [['pets',pets],['race',race]]){
      const start=Buffer.from((await capture(snapshot,null,true,0)).rgba16,'base64');
      const end=Buffer.from((await capture(snapshot,null,true,ROOM_LOOP_SECONDS)).rgba16,'base64');
      assert.equal(Buffer.compare(start,end),0,'Whole-scene animation loop endpoints differ');
      cases.push({name,identical:true,endpoint_sha256:createHash('sha256').update(start).digest('hex')});
    }
    await writeFile(new URL('animation-loop-proof.json',artifactDirectory),JSON.stringify({schema:1,synthetic_fixture:true,scene_sha256:sceneSha256,graphics,
      loop_seconds:ROOM_LOOP_SECONDS,intended_output_fps:ROOM_LOOP_FPS,
      sampled_phases:[0,ROOM_LOOP_SECONDS],full_cycle_exported:false,cases},null,2));
    console.log(`Whole-scene loop endpoints: ${JSON.stringify(cases)}`);
  }
  if(lightingProof){
    const directory=resumeLighting?new URL(resumeLighting+'/',artifactDirectory).pathname:await mkdtemp(new URL('lighting-proof-',artifactDirectory));
    const directoryStat=await lstat(directory);assert.ok(directoryStat.isDirectory()&&!directoryStat.isSymbolicLink());
    const lights=['lights.tall','lights.small','lights.soldering','lights.ceiling'];
    const replace=values=>({...captureSnapshot,records:captureSnapshot.records.map(record=>({...record,value:values[record.channel]??record.value}))});
    const context={'christmas.mode':'on','printers.h2c':'printing'};
    const colors=['#000000','#ff0000','#00ff00','#0000ff','#800000','#008000','#000080','#ffffff','#00ff80','#c89650'];
    const fixture=captureSnapshot.records.map(({channel,value,progress,unit})=>({channel,value:context[channel]??value,
      ...(progress===undefined?{}:{progress}),...(unit===undefined?{}:{unit})})).sort((a,b)=>a.channel.localeCompare(b.channel));
    const receipt={schema:1,synthetic_fixture:true,complete:false,scene_sha256:sceneSha256,graphics,width:captureWidth,height:captureHeight,exposure:1.05,seconds:1.25,lights,colors,context,fixture,files:[]};
    const expectedNames=new Set([...Array.from({length:16},(_,index)=>`lights-${index}.rgba16`),...colors.map((_,index)=>`color-${index}.rgba16`)]);
    const completed=new Set();
    if(resumeLighting){
      const previous=JSON.parse(await readFile(join(directory,'capture.json'),'utf8'));
      assert.deepEqual({...previous,files:[],complete:false},receipt,'Capture context/version changed; do not resume');
      assert.equal(previous.complete,false,'Already complete; use the saved evidence');
      for(const row of previous.files){
        assert.deepEqual(Object.keys(row).sort(),['file','sha256']);
        assert.ok(expectedNames.has(row.file)&&!completed.has(row.file));
        assert.equal((await lstat(join(directory,row.file))).isSymbolicLink(),false);
        const bytes=await readFile(join(directory,row.file));
        assert.equal(bytes.length,captureWidth*captureHeight*4*2);
        assert.equal(createHash('sha256').update(bytes).digest('hex'),row.sha256,'Saved frame checksum changed');
        receipt.files.push(row);completed.add(row.file);
      }
      console.log(`Resuming ${completed.size} verified frames; ${expectedNames.size-completed.size} missing`);
    }
    const checkpoint=async()=>{
      await writeFile(join(directory,'progress.json'),JSON.stringify(receipt,null,2));
      await rename(join(directory,'progress.json'),join(directory,'capture.json'));
    };
    const save=async(name,frame)=>{
      const bytes=Buffer.from(frame.rgba16,'base64');
      assert.equal(bytes.length,captureWidth*captureHeight*4*2);
      await writeFile(join(directory,name),bytes);
      receipt.files.push({file:name,sha256:createHash('sha256').update(bytes).digest('hex')});
      await checkpoint();
    };
    await checkpoint();
    console.log('Exporting all16 light combinations and10 RGB basis/reference captures; synthetic1080p');
    for(let mask=0;mask<16;mask++){
      if(completed.has(`lights-${mask}.rgba16`))continue;
      const values={...context,...Object.fromEntries(lights.map((name,index)=>[name,mask&(1<<index)?'on':'off']))};
      const frame=await capture(replace(values),null,true,1.25);
      await save(`lights-${mask}.rgba16`,frame);
    }
    for(const [index,color]of colors.entries()){
      if(completed.has(`color-${index}.rgba16`))continue;
      const frame=await capture(replace({...context,...Object.fromEntries(lights.map(name=>[name,'on'])),'cheerlights.color':color}),null,true,1.25);
      await save(`color-${index}.rgba16`,frame);
    }
    receipt.complete=true;await checkpoint();
    console.log(`Lighting proof captured: ${directory}`);
  }
  assert.deepEqual(await evaluate('fixtureErrors'),[]);
  assert.equal(await evaluate('typeof fixtureSocket'),'undefined');
  assert.equal(await evaluate('(()=>{try{__ambientRoomCapture.render({schema:1,records:[{executable:"no"}]},0);return false;}catch{return true;}})()'),true);
  const timings={schema:1,synthetic_fixture:true,scene_sha256:sceneSha256,graphics,
    captures:captureTimings.length,capture_roundtrip_ms:captureTimings,
    mean_ms:Math.round(captureTimings.reduce((sum,value)=>sum+value,0)/captureTimings.length)};
  await writeFile(new URL(`capture-timing-${nativeGPU?'native':'software'}.json`,artifactDirectory),JSON.stringify(timings,null,2));
  console.log(`Capture roundtrip: ${timings.captures} frames, mean ${timings.mean_ms}ms including readback/transfer`);
  console.log(`PASS: isolated Brave ${lightingOnly?'lighting-only capture (reuses previously validated synthetic inputs)':'observation/all18 channels/disconnect plus typed offline spherical capture'} without a network feed. Capture ${captureWidth}x${captureHeight}, shadows ${production?'enabled':'disabled'}. Artifacts: ${artifactDirectory.pathname}. Synthetic only; no live deployment acceptance.`);
}finally{
  clearTimeout(deadline);
  if(browser.exitCode===null&&browser.signalCode===null){stop('SIGTERM');await once(browser,'exit');}
  stop('SIGKILL');
  server.close();await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});
}
