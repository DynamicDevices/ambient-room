// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Dedicated finite export session. No user profile, TCP debugger, home feed or
// arbitrary served files. Retains the same browser sandbox and180s deadline.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import {connectCapturePipe} from './capture-cdp.mjs';
import {roomSnapshot} from '../public/room-contract.js';

export async function withOfflineRoomCapture(work,{signal,onTiming}={}){
  assert.ok(signal===undefined||signal instanceof AbortSignal,'AbortSignal required');
  assert.ok(onTiming===undefined||typeof onTiming==='function','Capture timing callback required');
  signal?.throwIfAborted();
  const assets=new Map();
  for(const name of ['room3d.html','room3d.css','room3d.bundle.js'])assets.set('/'+name,await readFile(new URL('../public/'+name,import.meta.url)));
  const sceneSha256=createHash('sha256').update(assets.get('/room3d.bundle.js')).digest('hex');
  const server=createServer((request,response)=>{
    const path=new URL(request.url,'http://127.0.0.1').pathname,body=assets.get(path);
    response.writeHead(body?200:404,{'Content-Type':path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':'text/html'});
    response.end(body??'Not found');
  });
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const profile=await mkdtemp(join(tmpdir(),'ambient-frame-export-'));
  const browser=spawn('/usr/bin/brave-browser',[
    '--headless=new','--no-first-run','--no-default-browser-check',
    '--disable-background-networking','--disable-sync','--disable-extensions',
    '--disable-dev-shm-usage','--use-gl=angle','--use-angle=gl',
    '--remote-debugging-pipe',`--user-data-dir=${profile}`,'about:blank',
  ],{detached:true,stdio:['ignore','ignore','ignore','pipe','pipe']});
  const stop=signal=>{try{process.kill(-browser.pid,signal);}catch(error){if(error.code!=='ESRCH')throw error;}};
  const deadline=setTimeout(()=>stop('SIGKILL'),180000);
  const abort=()=>stop('SIGTERM');
  signal?.addEventListener('abort',abort,{once:true});
  try{
    signal?.throwIfAborted();
    const cdp=connectCapturePipe(browser);
    const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
    const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
    await cdp('Page.enable',{},sessionId);
    const evaluate=async expression=>{
      const reply=await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true},sessionId);
      if(reply.exceptionDetails)throw Error('Offline capture evaluation failed: '+String(reply.exceptionDetails.exception?.description??reply.exceptionDetails.text).slice(0,600));
      return reply.result.value;
    };
    await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`
      window.exportErrors=[];addEventListener('error',event=>exportErrors.push(event.message));
      window.exportReady=new Promise((resolve,reject)=>{
        addEventListener('error',event=>reject(Error(event.message)),{once:true});
        addEventListener('unhandledrejection',event=>reject(Error(String(event.reason))),{once:true});
        const observer=new MutationObserver(()=>{if(document.documentElement.dataset.panorama==='ready'){observer.disconnect();resolve(true);}});
        observer.observe(document,{subtree:true,attributes:true});
      });
    `},sessionId);
    await cdp('Page.navigate',{url:`http://127.0.0.1:${server.address().port}/room3d.html?capture=room`},sessionId);
    await evaluate('exportReady');
    const graphics=await evaluate(`(()=>{
      const gl=document.querySelector('#room').getContext('webgl2'),extension=gl?.getExtension('WEBGL_debug_renderer_info');
      return {renderer:extension?gl.getParameter(extension.UNMASKED_RENDERER_WEBGL):null};
    })()`);
    assert.ok(typeof graphics.renderer==='string'&&!/swiftshader|llvmpipe|lavapipe|software/i.test(graphics.renderer),'Hardware rendering required for this export');
    const capture=async(values,seconds)=>{
      signal?.throwIfAborted();
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Only validated synthetic room records accepted');
      const expression=`__ambientRoomCapture.render(${JSON.stringify(snapshot)},${seconds},null,true)`;
      const started=performance.now();
      const result=await evaluate(onTiming?`(()=>{const start=performance.now(),result=${expression};return {...result,render_ms:performance.now()-start};})()`:expression);
      const received=performance.now();
      assert.equal(result.width,1920);assert.equal(result.height,1080);
      assert.equal(result.format,'linear-premultiplied-rgba16le');
      const bytes=Buffer.from(result.rgba16,'base64');assert.equal(bytes.length,1920*1080*4*2);
      onTiming?.({render_ms:result.render_ms,reply_and_decode_ms:performance.now()-started-result.render_ms,
        host_decode_ms:performance.now()-received,frame_bytes:bytes.length});
      return bytes;
    };
    console.log(JSON.stringify({phase:'capture-ready',scene_sha256:sceneSha256,graphics}));
    const result=await work({capture,sceneSha256,graphics});
    signal?.throwIfAborted();
    assert.deepEqual(await evaluate('exportErrors'),[]);
    return result;
  }catch(error){
    if(signal?.aborted)throw new DOMException('Offline capture stopped','AbortError');
    throw error;
  }finally{
    signal?.removeEventListener('abort',abort);
    if(browser.exitCode===null&&browser.signalCode===null){stop('SIGTERM');await once(browser,'exit');}
    clearTimeout(deadline);stop('SIGKILL');server.close();
    await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});
  }
}
