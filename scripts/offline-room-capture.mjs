// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Dedicated finite export session. No user profile, TCP debugger, home feed or
// arbitrary served files. Same sandbox; finite180s diagnostic/780s long deadline.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import {connectCapturePipe} from './capture-cdp.mjs';
import {roomSnapshot,ROOM_MAX_SNAPSHOT_BYTES} from '../public/room-contract.js';
import {validatedPlayerSnapshot} from '../public/room-player-display.js';
import {withLampStatusLayer} from './lamp-status-layer.mjs';
import {observedEncoder} from './browser-observed-encoder.mjs';
import {qualificationLimits} from './browser-room-transport.mjs';

export async function withOfflineRoomCapture(work,{signal,onTiming,sceneBundle,lampStatusLayerScene,lampStatusFloatRegion=false,lampStatusCubeRegion=false,lampStatusSampleMap=false,playerArtwork=false,renderBenchmark=false,observedDiagnostic=false,qualificationMode='diagnostic'}={}){
  const limits=qualificationLimits(qualificationMode);
  const observedEncoders=new Set();
  assert.ok(qualificationMode==='diagnostic'||observedDiagnostic,'Long mode requires an explicit observed qualification');
  assert.ok(sceneBundle===undefined||Buffer.isBuffer(sceneBundle)&&sceneBundle.length>0,'Explicit scene bundle must be nonempty bytes');
  // Own the candidate before yielding; the caller cannot change served bytes.
  // Default exports retain the frozen baseline. Never overwrite it for a test.
  const candidate=sceneBundle===undefined?undefined:Buffer.from(sceneBundle);
  assert.ok(signal===undefined||signal instanceof AbortSignal,'AbortSignal required');
  assert.ok(onTiming===undefined||typeof onTiming==='function','Capture timing callback required');
  assert.ok(typeof lampStatusFloatRegion==='boolean'&&(!lampStatusFloatRegion||lampStatusLayerScene!==undefined),'Float region needs bound status instrumentation');
  assert.ok(typeof lampStatusCubeRegion==='boolean'&&(!lampStatusCubeRegion||lampStatusLayerScene!==undefined&&!lampStatusFloatRegion),'Cube region needs separate bound instrumentation');
  assert.ok(typeof lampStatusSampleMap==='boolean'&&(!lampStatusSampleMap||lampStatusFloatRegion),'Sampling map needs float-region mode');
  assert.ok(typeof playerArtwork==='boolean'&&(!playerArtwork||candidate&&lampStatusLayerScene===undefined),'Artwork export needs an explicit uninstrumented candidate');
  assert.ok(typeof renderBenchmark==='boolean'&&(!renderBenchmark||candidate&&lampStatusLayerScene===undefined),'Render timing needs an explicit separate candidate');
  assert.ok(typeof observedDiagnostic==='boolean'&&(!observedDiagnostic||candidate&&renderBenchmark&&lampStatusLayerScene===undefined),'Observed diagnostic needs explicit uninstrumented draw candidate');
  assert.ok(!observedDiagnostic||signal instanceof AbortSignal,'Observed diagnostic needs a finite abort signal');
  signal?.throwIfAborted();
  const assets=new Map();
  for(const name of ['room3d.html','room3d.css'])assets.set('/'+name,await readFile(new URL('../public/'+name,import.meta.url)));
  assets.set('/room3d.bundle.js',candidate??await readFile(new URL('../public/room3d.bundle.js',import.meta.url)));
  if(playerArtwork)assets.set('/room-player-display.js',await readFile(new URL('../public/room-player-display.js',import.meta.url)));
  const sceneSha256=createHash('sha256').update(assets.get('/room3d.bundle.js')).digest('hex');
  if(lampStatusLayerScene!==undefined)assets.set('/room3d.bundle.js',withLampStatusLayer(assets.get('/room3d.bundle.js'),lampStatusLayerScene,{floatRegion:lampStatusFloatRegion,cubeRegion:lampStatusCubeRegion,sampleMap:lampStatusSampleMap}));
  const captureSha256=createHash('sha256').update(assets.get('/room3d.bundle.js')).digest('hex');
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
  const deadline=setTimeout(()=>stop('SIGKILL'),limits.browserMs);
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
    const capture=async(values,seconds,layer=null,playback=null,monitorProbe=null)=>{
      signal?.throwIfAborted();
      assert.ok(typeof seconds==='number'&&Number.isFinite(seconds)&&seconds>=0,'Finite capture time required');
      assert.ok(layer===null||lampStatusLayerScene!==undefined&&layer==='lampStatus','Only the explicit status diagnostic layer is supported');
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Only validated synthetic room records accepted');
      let checkedPlayback=null;
      if(playback!==null){
        assert.ok(candidate&&lampStatusLayerScene===undefined&&layer===null,'Playback references need an explicit uninstrumented candidate');
        assert.ok(Buffer.byteLength(JSON.stringify(playback))<=ROOM_MAX_SNAPSHOT_BYTES,'Playback metadata exceeds existing room message bound');
        checkedPlayback=validatedPlayerSnapshot(playback);
      }
      let expression=`__ambientRoomCapture.render(${JSON.stringify(snapshot)},${seconds},${JSON.stringify(layer)},true${checkedPlayback===null?'':','+JSON.stringify(checkedPlayback)})`;
      if(monitorProbe!==null){
        assert.ok(candidate&&lampStatusLayerScene===undefined&&layer===null&&playback===null,'Monitor probes need a separate explicit candidate');
        assert.ok(typeof monitorProbe==='string'&&['black','white','gray','red','green','blue'].includes(monitorProbe),'Known monitor probe required');
        expression=`__ambientRoomCapture.renderMonitorProbe(${JSON.stringify(snapshot)},${seconds},${JSON.stringify(monitorProbe)})`;
      }
      const started=performance.now();
      const result=await evaluate(onTiming?`(()=>{const start=performance.now(),result=${expression};return {...result,render_ms:performance.now()-start};})()`:expression);
      const received=performance.now();
      assert.equal(result.width,lampStatusCubeRegion?210:lampStatusFloatRegion?106:1920);assert.equal(result.height,lampStatusCubeRegion?90:lampStatusFloatRegion?33:1080);
      assert.equal(result.format,lampStatusCubeRegion?'cube-region-rgba16le':lampStatusFloatRegion?'linear-premultiplied-rgba32le':'linear-premultiplied-rgba16le');
      if(lampStatusFloatRegion){assert.equal(result.x,970);assert.equal(result.y,488);}
      if(lampStatusCubeRegion){assert.equal(result.x,300);assert.equal(result.y,420);assert.equal(result.face,5);}
      const bytes=Buffer.from(lampStatusFloatRegion?result.rgba32:result.rgba16,'base64');
      assert.equal(bytes.length,lampStatusCubeRegion?210*90*4*2:lampStatusFloatRegion?106*33*4*4:1920*1080*4*2);
      onTiming?.({render_ms:result.render_ms,reply_and_decode_ms:performance.now()-started-result.render_ms,
        host_decode_ms:performance.now()-received,frame_bytes:bytes.length});
      return bytes;
    };
    const captureDisplay=async(values,seconds)=>{
      signal?.throwIfAborted();
      assert.ok(candidate&&Number.isFinite(seconds)&&seconds>=0,'Explicit candidate and finite capture time required');
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Only validated synthetic room records accepted');
      const result=await evaluate(`__ambientRoomCapture.render(${JSON.stringify(snapshot)},${seconds})`);
      assert.equal(result.width,1920);assert.equal(result.height,1080);
      assert.ok(result.png.startsWith('data:image/png;base64,'));
      return Buffer.from(result.png.slice('data:image/png;base64,'.length),'base64');
    };
    const capturePreparedMonitor=async(values,seconds,rgba,{mipMode='gpu',cube=false}={})=>{
      signal?.throwIfAborted();
      assert.ok(candidate&&lampStatusLayerScene===undefined,'Prepared monitor needs explicit uninstrumented candidate');
      assert.ok(Buffer.isBuffer(rgba)&&rgba.length===640*360*4,'Exact original RGBA bytes required');
      for(let i=3;i<rgba.length;i+=4)assert.equal(rgba[i],255,'Opaque artwork required');
      assert.ok(Number.isFinite(seconds)&&seconds>=0&&typeof cube==='boolean'&&['gpu','canonical'].includes(mipMode));
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Validated synthetic room records required');
      const result=await evaluate(`__ambientRoomCapture.renderPreparedMonitor(${JSON.stringify(snapshot)},${seconds},${JSON.stringify(rgba.toString('base64'))},${JSON.stringify({mipMode,cube})})`);
      assert.equal(result.width,cube?1024:1920);assert.equal(result.height,cube?1024:1080);
      assert.equal(result.face,cube?1:null);assert.equal(result.format,cube?'cube-face-rgba16le':'linear-premultiplied-rgba16le');
      const bytes=Buffer.from(result.rgba16,'base64');assert.equal(bytes.length,(cube?1024*1024:1920*1080)*8);
      return bytes;
    };
    const captureMonitorCube=async(values,seconds,kind,playback=null)=>{
      signal?.throwIfAborted();
      assert.ok(candidate&&lampStatusLayerScene===undefined,'Monitor sampling needs an explicit uninstrumented candidate');
      assert.ok(typeof seconds==='number'&&Number.isFinite(seconds)&&seconds>=0,'Finite capture time required');
      assert.ok(['black','white','uv','lod','player'].includes(kind),'Known monitor sampling probe required');
      assert.ok(playback===null||Buffer.byteLength(JSON.stringify(playback))<=ROOM_MAX_SNAPSHOT_BYTES,'Bounded playback metadata required');
      const checked=playback===null?null:validatedPlayerSnapshot(playback);
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Validated synthetic room records required');
      const result=await evaluate(`__ambientRoomCapture.renderMonitorCube(${JSON.stringify(snapshot)},${seconds},${JSON.stringify(kind)},${JSON.stringify(checked)})`);
      assert.equal(result.width,1024);assert.equal(result.height,1024);assert.equal(result.face,1);assert.equal(result.format,'cube-face-rgba16le');
      const bytes=Buffer.from(result.rgba16,'base64');assert.equal(bytes.length,1024*1024*4*2);
      return {bytes,texturePng:result.texturePng};
    };
    const captureMonitorTransfer=async()=>{
      signal?.throwIfAborted();
      assert.ok(candidate&&lampStatusLayerScene===undefined,'Transfer probe needs an explicit uninstrumented candidate');
      const result=await evaluate('__ambientRoomCapture.sampleMonitorTransfer()');
      assert.equal(result.schema,1);assert.equal(result.kind,'monitor-srgb-transfer');
      assert.equal(result.values.length,256);
      assert.equal(result.values[0],0);assert.equal(result.values[255],1);
      assert.ok(result.values.every((value,index)=>typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=1&&(!index||value>result.values[index-1])));
      return result;
    };
    const captureMonitorMip=async(pattern,level,mode='gpu')=>{
      signal?.throwIfAborted();
      assert.ok(candidate&&lampStatusLayerScene===undefined,'Mip probe needs an explicit uninstrumented candidate');
      assert.ok(['ramp','detail'].includes(pattern)&&Number.isInteger(level)&&level>=0&&level<=3,'Known mip calibration required');
      assert.ok(['gpu','canonical'].includes(mode),'Known mip generation required');
      const result=await evaluate(`__ambientRoomCapture.sampleMonitorMip(${JSON.stringify(pattern)},${level},${JSON.stringify(mode)})`);
      assert.equal(result.schema,1);assert.equal(result.kind,'monitor-mip-calibration');
      assert.equal(result.pattern,pattern);assert.equal(result.level,level);assert.equal(result.format,'rgba32le');
      assert.equal(result.mode,mode);
      assert.equal(result.width,640/(2**level));assert.equal(result.height,360/(2**level));
      const bytes=Buffer.from(result.pixels,'base64');assert.equal(bytes.length,result.width*result.height*16);
      assert.ok(Number.isInteger(result.canvasReadback.changedChannels)&&result.canvasReadback.changedChannels>=0&&result.canvasReadback.changedChannels<=640*360*4);
      assert.ok(Number.isInteger(result.canvasReadback.maxByteError)&&result.canvasReadback.maxByteError>=0&&result.canvasReadback.maxByteError<=255);
      return {bytes,canvasReadback:result.canvasReadback};
    };
    const captureMonitorWeights=async(values,seconds)=>{
      signal?.throwIfAborted();
      assert.ok(candidate&&lampStatusLayerScene===undefined,'Monitor weights need an explicit uninstrumented candidate');
      assert.ok(typeof seconds==='number'&&Number.isFinite(seconds)&&seconds>=0,'Finite capture time required');
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Validated synthetic room records required');
      const result=await evaluate(`__ambientRoomCapture.sampleMonitorWeights(${JSON.stringify(snapshot)},${seconds})`);
      assert.deepEqual([result.x,result.y,result.width,result.height,result.face,result.format],[468,530,74,48,1,'monitor-projection-weights32le']);
      const bytes=Buffer.from(result.weights,'base64');assert.equal(bytes.length,74*48*4*4);
      return bytes;
    };
    const capturePlayerArtwork=async(playback,{cheerlightsColor=null}={})=>{
      signal?.throwIfAborted();assert.ok(playerArtwork,'Explicit artwork export required');
      assert.ok(cheerlightsColor===null||typeof cheerlightsColor==='string'&&/^#[0-9a-f]{6}$/i.test(cheerlightsColor),'Validated colour required');
      const checked=validatedPlayerSnapshot(playback);
      assert.ok(Buffer.byteLength(JSON.stringify(checked))<=ROOM_MAX_SNAPSHOT_BYTES,'Bounded playback required');
      const result=await evaluate(`(async()=>{const {drawRoomPlayer}=await import('/room-player-display.js');const canvas=document.createElement('canvas');canvas.width=640;canvas.height=360;drawRoomPlayer(canvas.getContext('2d'),${JSON.stringify(checked)},${JSON.stringify({cheerlightsColor})});return canvas.toDataURL('image/png');})()`);
      assert.ok(typeof result==='string'&&result.startsWith('data:image/png;base64,'),'Actual canvas PNG required');
      return Buffer.from(result.split(',')[1],'base64');
    };
    const benchmarkFrame=async(values,seconds)=>{
      signal?.throwIfAborted();assert.ok(renderBenchmark,'Explicit offline render benchmark required');
      assert.ok(typeof seconds==='number'&&Number.isFinite(seconds)&&seconds>=0,'Finite phase required');
      const now=Date.now(),snapshot={schema:1,records:values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
      assert.ok(roomSnapshot(snapshot,now),'Validated synthetic room state required');
      const result=await evaluate(`__ambientRoomCapture.benchmarkFrame(${JSON.stringify(snapshot)},${seconds})`);
      assert.deepEqual([result.width,result.height],[1920,1080]);
      assert.ok(typeof result.ms==='number'&&Number.isFinite(result.ms)&&result.ms>=0);return result;
    };
    const benchmarkCPU=async()=>{
      signal?.throwIfAborted();assert.ok(renderBenchmark,'Explicit offline process profile required');
      const {processInfo}=await cdp('SystemInfo.getProcessInfo',{});
      assert.ok(Array.isArray(processInfo));
      return processInfo.map(({type,id,cpuTime})=>{
        assert.ok(typeof type==='string'&&Number.isInteger(id)&&typeof cpuTime==='number'&&Number.isFinite(cpuTime)&&cpuTime>=0);
        return {type,id,cpuTime};
      });
    };
    const videoCodecSupport=async()=>{
      signal?.throwIfAborted();assert.ok(renderBenchmark,'Explicit offline render/encode investigation required');
      // Capability query only: no camera/microphone, user profile, codec install
      // or changed browser flags. A support claim is not an actual encode.
      return evaluate(`(async()=>{
        const result={secureContext:isSecureContext,videoEncoder:typeof VideoEncoder!=='undefined',videoFrame:typeof VideoFrame!=='undefined',mediaRecorder:typeof MediaRecorder!=='undefined',configs:[]};
        if(result.videoEncoder)for(const codec of ['avc1.420028','vp8'])for(const hardwareAcceleration of ['prefer-hardware','prefer-software']){
          const config={codec,width:1920,height:1080,bitrate:6000000,framerate:20,latencyMode:'realtime',hardwareAcceleration};
          if(codec.startsWith('avc1'))config.avc={format:'annexb'};
          try{const checked=await VideoEncoder.isConfigSupported(config);result.configs.push({codec,hardwareAcceleration,supported:checked.supported});}
          catch(error){result.configs.push({codec,hardwareAcceleration,supported:false,error:error.name});}
        }
        if(result.mediaRecorder)result.mediaRecorderTypes=['video/webm;codecs=vp8','video/webm;codecs=vp9','video/mp4;codecs=avc1.420028'].map(type=>({type,supported:MediaRecorder.isTypeSupported(type)}));
        return result;
      })()`);
    };
    const encodeRoomVideo=async(frames,{warmupFrames=0}={})=>{
      signal?.throwIfAborted();assert.ok(renderBenchmark,'Explicit offline render/encode investigation required');
      assert.ok(Array.isArray(frames)&&frames.length>0&&frames.length<=320,'Finite existing320-phase workload bound required');
      assert.ok(Number.isInteger(warmupFrames)&&warmupFrames>=0&&warmupFrames<frames.length,'Warmup must leave measured frames');
      const now=Date.now(),checked=frames.map(frame=>{
        assert.ok(frame&&Object.keys(frame).every(key=>['values','seconds'].includes(key))&&Array.isArray(frame.values)
          &&Number.isFinite(frame.seconds)&&frame.seconds>=0,'Explicit synthetic frame and finite phase required');
        const snapshot={schema:1,records:frame.values.map(row=>({...row,observed_at:new Date(now).toISOString(),expires_at:now+90000}))};
        assert.ok(roomSnapshot(snapshot,now),'Validated synthetic room state required');return {snapshot,seconds:frame.seconds};
      });
      const result=await evaluate(`(async()=>{
        const frames=${JSON.stringify(checked)},warmupFrames=${warmupFrames},chunks=[],rows=[];
        const config={codec:'avc1.420028',width:1920,height:1080,bitrate:6000000,framerate:20,latencyMode:'realtime',hardwareAcceleration:'prefer-software',avc:{format:'annexb'}};
        const supported=await VideoEncoder.isConfigSupported(config);if(!supported.supported)throw new Error('Requested software H264 configuration unavailable');
        let failure=null,total=0,warmup_ms=0,submitted=0,peak_in_flight=0;
        const encoder=new VideoEncoder({error:error=>{failure=error;},output:chunk=>{
          total+=chunk.byteLength;if(total>16*1024*1024){failure=new Error('Encoded reply exceeds existing capture pipe payload allowance');return;}
          const bytes=new Uint8Array(chunk.byteLength);chunk.copyTo(bytes);chunks.push({bytes,timestamp:chunk.timestamp,type:chunk.type,output_ms:performance.now()-started});
        }});
        const started=performance.now();
        try{
          encoder.configure(config);
          for(let index=0;index<frames.length;index++){
            if(failure)throw failure;
            const output_wait_ms=0;
            const input=frames[index],draw=__ambientRoomCapture.benchmarkFrame(input.snapshot,input.seconds);
            const copyStarted=performance.now();
            const frame=new VideoFrame(document.querySelector('#room'),{timestamp:index*50000,duration:50000});
            const frame_copy_ms=performance.now()-copyStarted,submitStarted=performance.now();
            try{encoder.encode(frame,{keyFrame:index===0});}finally{frame.close();}
            submitted++;peak_in_flight=Math.max(peak_in_flight,submitted-chunks.length);
            const encode_submit_ms=performance.now()-submitStarted;
            let flush_ms=0;
            // Retain bounded four-frame batches. A release-one output-wait
            // experiment did not improve measured throughput; do not adopt it.
            if(submitted-chunks.length>=4||index+1===warmupFrames){const flushStarted=performance.now();await encoder.flush();flush_ms=performance.now()-flushStarted;}
            rows.push({index,render_ms:draw.ms,calls:draw.calls,frame_copy_ms,encode_submit_ms,output_wait_ms,flush_ms});
            if(index+1===warmupFrames)warmup_ms=performance.now()-started;
          }
          const finalFlushStarted=performance.now();await encoder.flush();const final_flush_ms=performance.now()-finalFlushStarted;if(failure)throw failure;
          const elapsed=performance.now()-started,bytes=new Uint8Array(total),metadata=[];let offset=0;
          for(const chunk of chunks){bytes.set(chunk.bytes,offset);metadata.push({offset,size:chunk.bytes.length,timestamp:chunk.timestamp,type:chunk.type,output_ms:chunk.output_ms});offset+=chunk.bytes.length;}
          let binary='';for(let index=0;index<bytes.length;index+=16384)binary+=String.fromCharCode(...bytes.subarray(index,index+16384));
          return {config,frames:frames.length,peak_in_flight,warmup_frames:warmupFrames,warmup_ms,measured_frames:frames.length-warmupFrames,
            measured_encode_and_draw_ms:elapsed-warmup_ms,chunks:metadata,rows,final_flush_ms,encode_and_draw_ms:elapsed,bytes:total,data:btoa(binary),paced:false,audio:false};
        }finally{if(encoder.state!=='closed')encoder.close();}
      })()`);
      assert.equal(result.frames,frames.length);assert.equal(result.chunks.length,frames.length,'Every submitted frame must produce an encoded chunk');
      assert.ok(Number.isInteger(result.peak_in_flight)&&result.peak_in_flight<=4,'Four submitted-but-not-output frames maximum');
      const bytes=Buffer.from(result.data,'base64');assert.equal(bytes.length,result.bytes);delete result.data;
      let offset=0;result.chunks.forEach((chunk,index)=>{
        assert.equal(chunk.offset,offset);assert.equal(chunk.timestamp,index*50000);assert.ok(chunk.size>0);offset+=chunk.size;
      });assert.equal(offset,bytes.length);
      return {bytes,report:result};
    };
    console.log(JSON.stringify({phase:'capture-ready',scene_sha256:sceneSha256,graphics}));
    const result=await work({capture,captureDisplay,capturePreparedMonitor,captureMonitorCube,captureMonitorTransfer,captureMonitorMip,captureMonitorWeights,capturePlayerArtwork,benchmarkFrame,benchmarkCPU,videoCodecSupport,encodeRoomVideo,
      playerSourceSha256:playerArtwork?createHash('sha256').update(assets.get('/room-player-display.js')).digest('hex'):null,
      sceneSha256,captureSha256,graphics,
      openObservedEncoder:observedDiagnostic?async({clockNow,rendererBindingSha256}={})=>{
        const encoder=await observedEncoder({evaluate,sceneSha256,rendererBindingSha256,signal,clockNow,mode:qualificationMode,onActiveDeadline:()=>stop('SIGKILL')});
        observedEncoders.add(encoder);return encoder;
      }:undefined});
    signal?.throwIfAborted();
    assert.deepEqual(await evaluate('exportErrors'),[]);
    return result;
  }catch(error){
    if(signal?.aborted)throw new DOMException('Offline capture stopped','AbortError');
    throw error;
  }finally{
    await Promise.allSettled([...observedEncoders].map(encoder=>encoder.close()));
    signal?.removeEventListener('abort',abort);
    if(browser.exitCode===null&&browser.signalCode===null){stop('SIGTERM');await once(browser,'exit');}
    clearTimeout(deadline);stop('SIGKILL');server.close();
    await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});
  }
}
