// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite local acceptance check in a fresh Brave profile; never the user's browser.
import {mkdtemp,mkdir,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {connectCapturePipe} from './capture-cdp.mjs';

const profile=await mkdtemp(join(tmpdir(),'ambient-features-'));
const output=resolve('artifacts/christmas-riley-preview.png');
const url=process.env.AMBIENT_FIXTURE_URL??'http://127.0.0.1:8787/explore/?christmas=on&wardrobe=closed';
const fullRoomFixture=process.env.AMBIENT_FIXTURE_ROOM_STATE;
if(!/^http:\/\/127\.0\.0\.1:\d+\/explore\//.test(url))throw new Error('Only a loopback preview is allowed');
const browser=spawn('/usr/bin/brave-browser',[
  '--headless=new','--no-first-run','--no-default-browser-check',
  '--disable-background-networking','--disable-sync','--disable-extensions',
  '--disable-dev-shm-usage','--hide-scrollbars','--force-device-scale-factor=1',
  '--use-gl=angle','--use-angle=swiftshader-webgl','--remote-debugging-pipe',
  '--window-size=1440,1100',`--user-data-dir=${profile}`,'about:blank'
],{detached:true,stdio:['ignore','ignore','pipe','pipe','pipe']});
browser.stderr.on('data',()=>{});
function stop(signal='SIGTERM'){if(browser.pid)try{process.kill(-browser.pid,signal);}catch(error){if(error.code!=='ESRCH')throw error;}}
const deadline=setTimeout(()=>stop(),30000);
let cdp;
try{
  cdp=connectCapturePipe(browser);
  const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
  await cdp('Page.enable',{},sessionId);
  await cdp('Runtime.enable',{},sessionId);
  if(process.env.AMBIENT_FIXTURE_ASSERTION){
    await cdp('Network.enable',{},sessionId);
    await cdp('Network.setExtraHTTPHeaders',{headers:{'Cf-Access-Jwt-Assertion':process.env.AMBIENT_FIXTURE_ASSERTION}},sessionId);
  }
  await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false},sessionId);
  if(fullRoomFixture){
    const snapshot=JSON.parse(fullRoomFixture);
    if(Buffer.byteLength(fullRoomFixture)>16384||snapshot.schema!==1||snapshot.records.length!==18)throw new Error('Invalid synthetic fixture');
    // Fixture-only injection: production assets and policies remain untouched.
    // This qualifies packaged visuals, not actual HA/WebSocket delivery.
    await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`window.WebSocket=class {
      constructor(url){const target=new URL(url);if(target.protocol!=='wss:'||target.hostname!=='127.0.0.1'||target.pathname!=='/api/live/room')throw new Error('Unexpected fixture socket');
        setTimeout(()=>this.onmessage?.({data:${JSON.stringify(fullRoomFixture)}}),0);}
      close(){} };`},sessionId);
  }
  await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.__roomReady=new Promise((resolve,reject)=>{
      addEventListener('error',()=>reject(new Error('Page script error')),{once:true});
      addEventListener('unhandledrejection',()=>reject(new Error('Page promise error')),{once:true});
      const observer=new MutationObserver(()=>{
        const failure=document.querySelector('#failure');
        if(failure && !failure.hidden){observer.disconnect();reject(new Error(failure.textContent));}
        if(document.querySelector('#scene-status')?.textContent==='Your room · 3D prototype'){
          observer.disconnect();requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true)));
        }
      });observer.observe(document,{subtree:true,childList:true,attributes:true,characterData:true});
    });window.__roomReady.catch(()=>{});
  `},sessionId);
  const navigation=await cdp('Page.navigate',{url},sessionId);
  if(navigation.errorText)throw new Error('Local navigation failed');
  const ready=await cdp('Runtime.evaluate',{expression:'window.__roomReady',awaitPromise:true,returnByValue:true},sessionId);
  if(ready.exceptionDetails || ready.result?.value!==true)throw new Error('Local WebGL preview failed');
  if(fullRoomFixture){
    const fed=await cdp('Runtime.evaluate',{expression:`new Promise(resolve=>{
      const check=()=>document.querySelector('#christmas-mode')?.value==='on'&&document.querySelector('#panda-presence')?.value==='present';
      if(check())return resolve(true);
      const observer=new MutationObserver(()=>{if(check()){observer.disconnect();resolve(true);}});
      observer.observe(document,{subtree:true,childList:true,characterData:true});
    })`,awaitPromise:true,returnByValue:true},sessionId);
    if(fed.result?.value!==true)throw new Error('Synthetic room state did not render');
  }
  const state=await cdp('Runtime.evaluate',{expression:`JSON.stringify({christmas:document.querySelector('#christmas-mode').value,riley:document.querySelector('#riley-presence').value,panda:document.querySelector('#panda-presence').value,wardrobe:document.querySelector('#wardrobe-door').value,credit:document.querySelector('footer').textContent.includes('Hans Scharler')})`,returnByValue:true},sessionId);
  const values=JSON.parse(state.result.value);
  if(values.christmas!=='on' || values.riley!=='present' || values.panda!=='present' || values.wardrobe!=='closed' || !values.credit)throw new Error('Preview controls or attribution failed');
  const scrolling=await cdp('Runtime.evaluate',{expression:`(()=>{const panel=document.querySelector('aside'),view=document.querySelector('.viewport');const before=view.getBoundingClientRect();const pageY=scrollY;panel.scrollTop=panel.scrollHeight;const after=view.getBoundingClientRect();const ok=panel.scrollTop>0 && panel.clientHeight<panel.scrollHeight && before.top===after.top && before.bottom===after.bottom && scrollY===pageY && before.top>=0 && before.bottom<=innerHeight;panel.scrollTop=0;return ok})()`,returnByValue:true},sessionId);
  if(scrolling.result?.value!==true)throw new Error('Atmosphere must scroll independently with the entire room visible');
  const screenshot=()=>cdp('Page.captureScreenshot',{format:'png',clip:{x:0,y:0,width:1440,height:1100,scale:1}},sessionId);
  const closed=await screenshot();await mkdir(resolve('artifacts'),{recursive:true});
  await writeFile(resolve('artifacts/wardrobe-closed-preview.png'),Buffer.from(closed.data,'base64'));
  // Inspect the exposed guest wall from inside, not through the cutaway wall.
  // Use the ordinary viewer controls; no model/debug backdoor is introduced.
  await cdp('Runtime.evaluate',{expression:`new Promise(resolve=>{
    document.querySelector('#inside').click();
    const canvas=document.querySelector('canvas');
    for(let i=0;i<24;i++)canvas.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft',bubbles:true}));
    for(let i=0;i<10;i++)canvas.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowUp',bubbles:true}));
    for(let i=0;i<4;i++)document.querySelector('#zoom-out').click();
    requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true)));
  })`,awaitPromise:true,returnByValue:true},sessionId);
  const cards=await screenshot();await writeFile(resolve('artifacts/christmas-cards-wall-preview.png'),Buffer.from(cards.data,'base64'));
  await cdp('Runtime.evaluate',{expression:`document.querySelector('#overview').click()`,returnByValue:true},sessionId);
  if(fullRoomFixture){
    const readOnly=await cdp('Runtime.evaluate',{expression:`['lamp','small-lamp','desk-light','ceiling-light','time','hue','panda-presence','riley-presence','christmas-mode','wardrobe-door','scalextric-mode'].every(id=>document.getElementById(id).disabled)`,returnByValue:true},sessionId);
    if(readOnly.result?.value!==true)throw new Error('Observed room controls must stay read only');
    console.log(JSON.stringify({ok:true,syntheticRoomSocket:true,readOnly:true,credit:values.credit,sandbox:'default retained'}));
  }else{
  const toggled=await cdp('Runtime.evaluate',{expression:`new Promise(resolve=>{const select=document.querySelector('#wardrobe-door');select.value='open';select.dispatchEvent(new Event('change',{bubbles:true}));setTimeout(()=>resolve(select.value==='open' && document.querySelector('#failure').hidden),2200);})`,awaitPromise:true,returnByValue:true},sessionId);
  if(toggled.exceptionDetails || toggled.result?.value!==true)throw new Error('Wardrobe control failed');
  const {data}=await screenshot();await writeFile(output,Buffer.from(data,'base64'));
  const raced=await cdp('Runtime.evaluate',{expression:`new Promise(resolve=>{const select=document.querySelector('#scalextric-mode');select.value='on';select.dispatchEvent(new Event('change',{bubbles:true}));setTimeout(()=>resolve(select.value==='on' && document.querySelector('#failure').hidden),1500);})`,awaitPromise:true,returnByValue:true},sessionId);
  if(raced.exceptionDetails || raced.result?.value!==true)throw new Error('Race control failed');
  const raceShot=await screenshot();await writeFile(resolve('artifacts/scalextric-race-preview.png'),Buffer.from(raceShot.data,'base64'));
  const restored=await cdp('Runtime.evaluate',{expression:`new Promise(resolve=>{const select=document.querySelector('#scalextric-mode');select.value='off';select.dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('#inside').click();for(let i=0;i<5;i++)document.querySelector('#zoom-in').click();requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(document.querySelector('#panda-presence').value==='present' && document.querySelector('#riley-presence').value==='present')));})`,awaitPromise:true,returnByValue:true},sessionId);
  if(restored.exceptionDetails || restored.result?.value!==true)throw new Error('Pet preview did not restore');
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',x:570,y:560,button:'left',buttons:1,clickCount:1},sessionId);
  await cdp('Input.dispatchMouseEvent',{type:'mouseMoved',x:570,y:660,button:'left',buttons:1},sessionId);
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',x:570,y:660,button:'left',buttons:0,clickCount:1},sessionId);
  await cdp('Runtime.evaluate',{expression:'new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))',awaitPromise:true},sessionId);
  const petShot=await cdp('Page.captureScreenshot',{format:'png',clip:{x:40,y:298,width:1056,height:620,scale:1}},sessionId);
  await writeFile(resolve('artifacts/panda-riley-corner-preview.png'),Buffer.from(petShot.data,'base64'));
  console.log(JSON.stringify({ok:true,url,output,...values,wardrobeAfterToggle:'open',raceToggleAndRestore:true,sandbox:'default retained'}));
  }
}finally{
  clearTimeout(deadline);
  const exited=browser.exitCode===null && browser.signalCode===null?once(browser,'exit'):Promise.resolve();
  stop();const force=setTimeout(()=>stop('SIGKILL'),3000);
  try{await exited;}finally{clearTimeout(force);stop('SIGKILL');for(const pipe of browser.stdio)pipe?.destroy();}
  await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});
}
