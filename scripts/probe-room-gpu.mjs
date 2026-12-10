// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite local graphics probe; no network, user session, sandbox bypass or install.
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {connectCapturePipe} from './capture-cdp.mjs';

if(process.argv.slice(2).some(argument=>argument!=='--native'))throw Error('Only --native is supported');
const native=process.argv.includes('--native');
const profile=await mkdtemp(join(tmpdir(),'ambient-gpu-probe-'));
const browser=spawn('/usr/bin/brave-browser',[
  '--headless=new','--no-first-run','--no-default-browser-check',
  '--disable-background-networking','--disable-sync','--disable-extensions',
  '--disable-dev-shm-usage','--use-gl=angle',`--use-angle=${native?'gl':'swiftshader-webgl'}`,
  '--remote-debugging-pipe',`--user-data-dir=${profile}`,'about:blank',
],{detached:true,stdio:['ignore','ignore','ignore','pipe','pipe']});
const stop=signal=>{try{process.kill(-browser.pid,signal);}catch(error){if(error.code!=='ESRCH')throw error;}};
const deadline=setTimeout(()=>stop('SIGKILL'),30000);
try{
  const cdp=connectCapturePipe(browser);
  const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
  const result=await cdp('Runtime.evaluate',{returnByValue:true,expression:`(()=>{
    const canvas=document.createElement('canvas'),gl=canvas.getContext('webgl2');
    if(!gl)return {available:false};
    const extension=gl.getExtension('WEBGL_debug_renderer_info');
    return {available:true,version:gl.getParameter(gl.VERSION),
      vendor:extension?gl.getParameter(extension.UNMASKED_VENDOR_WEBGL):null,
      renderer:extension?gl.getParameter(extension.UNMASKED_RENDERER_WEBGL):null};
  })()`},sessionId);
  if(result.exceptionDetails)throw Error('Graphics probe failed');
  const value=result.result.value;
  const hardware=value.available&&typeof value.renderer==='string'&&!/swiftshader|llvmpipe|lavapipe|software/i.test(value.renderer);
  console.log(JSON.stringify({requested:native?'native':'software',hardware,...value}));
}finally{
  if(browser.exitCode===null&&browser.signalCode===null){stop('SIGTERM');await once(browser,'exit');}
  clearTimeout(deadline);stop('SIGKILL');
  await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});
}
