// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite synthetic coefficient/held-out capture, never runtime admission.
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,lstat,realpath} from 'node:fs/promises';
import {constants} from 'node:fs';
import {join,dirname,basename,isAbsolute} from 'node:path';
import {createHash} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lightInteractionCases,FIXTURE_LIGHTS} from './room-light-fixtures.mjs';
import {ROOM_LOOP_SECONDS,ROOM_LOOP_FPS} from '../public/room-animation.js';
import {captureStopControl} from './capture-stop.mjs';
import {monitorProjectionPartition} from './monitor-projection-partition.mjs';
import {boundedRegularBytes as bound} from './monitor-sampling-source.mjs';

const args=process.argv.slice(2);
let phaseIndex=0;
if(args.includes('--phase-index')){
  const index=args.indexOf('--phase-index');
  assert.ok((index===2||index===3)&&args.length===index+2,'Place --phase-index N after the existing positional arguments');
  assert.match(args[index+1],/^(0|[1-9][0-9]*)$/,'Exact nonnegative phase index required');
  phaseIndex=Number(args[index+1]);args.splice(index,2);
}
assert.ok(Number.isSafeInteger(phaseIndex)&&phaseIndex<ROOM_LOOP_SECONDS*ROOM_LOOP_FPS,'Phase must be inside the complete room cycle');
assert.ok(args.length===2||args.length===3,'Usage: export-room-monitor-light-response.mjs PREPARED_SAMPLING_ROOT PRIVATE_OUTPUT_PARENT [EXACT_INCOMPLETE_CAPTURE_ROOT] [--phase-index N]');
const seconds=phaseIndex/ROOM_LOOP_FPS;
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const original=JSON.parse(await bound(join(args[0],'sampling.json'),16384));
assert.equal(original.kind,'ambient-room-monitor-sampling-experiment');
assert.equal(original.synthetic_fixture,true);assert.equal(original.complete,true);
assert.equal(original.artwork_origin,'original-source-prepared-bytes');assert.equal(original.mip_mode,'canonical');
const record=original.records.find(row=>row.kind==='player');
assert.equal(record.original_rgba_file,'player-original.rgba8');
const rgba=await bound(join(args[0],record.original_rgba_file),640*360*4);
assert.equal(rgba.length,640*360*4);assert.equal(sha(rgba),record.original_rgba_sha256);
const bundle=await bound(join(args[0],'room3d.bundle.js'),16*1024*1024);
assert.equal(sha(bundle),original.scene_sha256);
const source=await bound(join(args[0],'room-player-display.js'),1024*1024);
assert.equal(sha(source),original.player_source_sha256);
const resume=args.length===3;
const verifiedNames=new Set();
let root;
if(resume){
  assert.ok(isAbsolute(args[2]));root=args[2];
  const stat=await lstat(root);assert.ok(stat.isDirectory()&&!stat.isSymbolicLink());
  assert.equal(dirname(await realpath(root)),await realpath(args[1]));
  assert.match(basename(root),/^monitor-light-response-[A-Za-z0-9]+$/);
  assert.equal(sha(await bound(join(root,'room3d.bundle.js'),16*1024*1024)),sha(bundle));
  assert.equal(sha(await bound(join(root,'player-original.rgba8'),rgba.length)),sha(rgba));
  assert.equal(sha(await bound(join(root,'room-player-display.js'),source.length)),sha(source));
  let completed=false;
  try{await lstat(join(root,'capture.json'));completed=true;}catch(error){if(error.code!=='ENOENT')throw error;}
  assert.equal(completed,false,'Capture already has a final manifest; check it instead of resuming');
  {
    const partial=JSON.parse(await bound(join(root,'capture.partial.json'),65536));
    assert.equal(partial.kind,'ambient-room-monitor-light-response-capture');
    assert.equal(partial.scene_sha256,original.scene_sha256);
    assert.equal(partial.seconds,seconds,'Resumed monitor phase changed');
    assert.equal(JSON.stringify(partial.values),JSON.stringify(original.values));
    assert.ok(Array.isArray(partial.rows)&&partial.rows.length>0&&partial.rows.length<=40,'Committed capture prefix required');
    const contract=lightInteractionCases('pets',seconds).rows;
    const references=[partial.uv,partial.lod,partial.projection,partial.projection_origin,partial.transfer];
    for(const [index,row] of partial.rows.entries()){
      for(const field of ['id','mask','color','basis'])assert.equal(row[field],contract[index][field],'Resumed capture case plan changed');
      references.push(row.black,row.white,...(row.basis?[]:[row.player,row.spherical]));
    }
    const verifyReference=async row=>{
      assert.ok(row&&typeof row.file==='string'&&basename(row.file)===row.file&&!['.','..'].includes(row.file));
      assert.ok(Number.isSafeInteger(row.bytes)&&row.bytes>0&&row.bytes<=1920*1080*8);
      assert.match(row.sha256,/^[a-f0-9]{64}$/);
      const bytes=await bound(join(root,row.file),row.bytes);
      assert.equal(bytes.length,row.bytes);assert.equal(sha(bytes),row.sha256,'Committed capture payload changed');
      verifiedNames.add(row.file);
      return bytes;
    };
    let origin;
    for(const row of references){
      const bytes=await verifyReference(row);
      if(row===partial.projection_origin)origin=JSON.parse(bytes);
    }
    assert.equal(origin.original?.file,'projection-original.weights32','Exact original projection descriptor required');
    assert.equal(origin.original.bytes,48*74*4*4,'Exact original projection size required');
    await verifyReference(origin.original);
  }
}else{
  root=await mkdtemp(join(args[1],'monitor-light-response-'));
  await writeFile(join(root,'room3d.bundle.js'),bundle,{flag:'wx',mode:0o600});
  await writeFile(join(root,'player-original.rgba8'),rgba,{flag:'wx',mode:0o600});
  await writeFile(join(root,'room-player-display.js'),source,{flag:'wx',mode:0o600});
}
const controller=new AbortController();
const stop=captureStopControl();
const signal=AbortSignal.any([controller.signal,stop.signal]);
const timer=setTimeout(()=>controller.abort(new Error('finite monitor light capture expired')),150000);
console.log(JSON.stringify({phase:'monitor-light-start',root,phase_index:phaseIndex}));
try{
  const result=await withOfflineRoomCapture(async api=>{
    const {captureMonitorCube,capturePreparedMonitor,captureMonitorWeights,captureMonitorTransfer,
      sceneSha256,captureSha256,graphics}=api;
    assert.equal(sceneSha256,original.scene_sha256);
    const rows=[];
    const started=performance.now();
    const save=async(name,bytes)=>{
      await writeFile(join(root,name),bytes,{flag:'wx',mode:0o600});
      return {file:name,bytes:bytes.length,sha256:sha(bytes)};
    };
    const take=async(name,size,produce,recheck=false,exact=true)=>{
      if(resume){
        let prior=null;
        try{prior=await bound(join(root,name),size);}catch(error){if(error.code!=='ENOENT')throw error;}
        if(prior!==null){
          if(exact)assert.equal(prior.length,size);
          if(recheck||!verifiedNames.has(name))assert.equal(sha(await produce()),sha(prior),'Resumed capture source/backend probe changed');
          return {file:name,bytes:prior.length,sha256:sha(prior)};
        }
      }
      const bytes=await produce();if(exact)assert.equal(bytes.length,size);
      return save(name,bytes);
    };
    let uv,lod,projection,projectionOrigin,transfer;
    const manifest=complete=>({schema:1,kind:'ambient-room-monitor-light-response-capture',synthetic_fixture:true,complete,
      scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,seconds,values:original.values,
      source_owned_rgba:{file:'player-original.rgba8',bytes:rgba.length,sha256:sha(rgba)},
      player_source_sha256:sha(source),uv,lod,projection,projection_origin:projectionOrigin,transfer,rows,
      recovered_partial_capture:resume,rechecked_shared_probes:resume,
      artwork_scope:'Fixed original source-owned diagnostic texture; not a live colour-clock player',
      continuous_cycle_qualified:false,native_qualified:false,live_acceptance:false,
      credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'});
    for(const sample of lightInteractionCases('pets',seconds).rows){
      // Yield a clean prefix before the existing cooperative/outer deadlines.
      // Saved phases may resume under their exact source and phase bindings.
      if(rows.length&&performance.now()-started>=110000){
        return {root,rows:rows.length,complete:false,cleanly_yielded:true,phase_index:phaseIndex};
      }
      const {id,mask,color,basis}=sample;
      const values=original.values.map(row=>{
        const lamp=FIXTURE_LIGHTS.indexOf(row.channel);
        return {...row,...(lamp>=0?{value:mask&(1<<lamp)?'on':'off'}:
          row.channel==='cheerlights.color'?{value:color}:{})};
      });
      const black=await take(id+'-black.rgba16',1024*1024*4*2,
        async()=>(await captureMonitorCube(values,seconds,'black',null)).bytes,rows.length===0);
      const white=await take(id+'-white.rgba16',1024*1024*4*2,
        async()=>(await captureMonitorCube(values,seconds,'white',null)).bytes,rows.length===0);
      if(rows.length===0){
        uv=await take('uv.rgba16',1024*1024*4*2,async()=>(await captureMonitorCube(values,seconds,'uv',null)).bytes,true);
        lod=await take('lod.rgba16',1024*1024*4*2,async()=>(await captureMonitorCube(values,seconds,'lod',null)).bytes,true);
        projection=await take('projection.weights32',48*74*4*4,async()=>{
          const rawRecord=await take('projection-original.weights32',48*74*4*4,
            ()=>captureMonitorWeights(values,seconds),true);
          const raw=await bound(join(root,rawRecord.file),rawRecord.bytes);
          const {bytes,method}=monitorProjectionPartition(raw);
          // Both partial and final manifests bind this original/corrected
          // provenance chain, including source, generation and exact phase.
          projectionOrigin=await take('projection-origin.json',2048,async()=>Buffer.from(JSON.stringify({
            method,original:rawRecord,corrected_sha256:sha(bytes),scene_sha256:sceneSha256,
            capture_sha256:captureSha256,seconds})),true,false);
          return bytes;
        },true);
        transfer=await take('transfer.json',16384,async()=>Buffer.from(JSON.stringify(await captureMonitorTransfer())),true,false);
      }
      const captured={id,mask,color,basis,black,white};
      if(!basis){
        captured.player=await take(id+'-player.rgba16',1024*1024*4*2,
          ()=>capturePreparedMonitor(values,seconds,rgba,{mipMode:'canonical',cube:true}));
        captured.spherical=await take(id+'-spherical.rgba16',1920*1080*4*2,
          ()=>capturePreparedMonitor(values,seconds,rgba,{mipMode:'canonical'}));
      }
      rows.push(captured);
      await writeFile(join(root,'capture.partial.json'),JSON.stringify(manifest(false)),{
        flag:constants.O_WRONLY|constants.O_CREAT|constants.O_TRUNC|constants.O_NOFOLLOW,mode:0o600});
      console.log(JSON.stringify({phase:'monitor-light-pair-captured',id,mask,color,basis}));
    }
    await writeFile(join(root,'capture.json'),JSON.stringify(manifest(true)),{flag:'wx',mode:0o600});
    return {root,rows:rows.length,complete:true,native_qualified:false};
  },{sceneBundle:bundle,signal});
  console.log(JSON.stringify(result));
}catch(error){
  if(!stop.signal.aborted||error.name!=='AbortError')throw error;
  let committedRows=0;
  try{
    const saved=JSON.parse(await bound(join(root,'capture.partial.json'),65536));
    assert.equal(saved.seconds,seconds);assert.equal(saved.scene_sha256,original.scene_sha256);
    committedRows=saved.rows.length;
  }catch(readError){if(readError.code!=='ENOENT')throw readError;}
  let captureComplete=false;
  try{
    const saved=JSON.parse(await bound(join(root,'capture.json'),65536));
    assert.equal(saved.seconds,seconds);assert.equal(saved.scene_sha256,original.scene_sha256);
    assert.equal(saved.complete,true);captureComplete=true;
  }catch(readError){if(readError.code!=='ENOENT')throw readError;}
  console.log(JSON.stringify({phase:'monitor-light-interrupted',root,phase_index:phaseIndex,
    signal:stop.reason,committed_rows:committedRows,capture_complete:captureComplete,
    resumable:committedRows>0&&!captureComplete,
    browser_cleanup_completed:true,complete_cycle:false}));
  process.exitCode=stop.reason==='SIGINT'?130:143;
}finally{clearTimeout(timer);stop.dispose();}
