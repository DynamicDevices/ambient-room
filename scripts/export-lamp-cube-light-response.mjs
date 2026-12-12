// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// One bounded pose, using the existing28-term lamp/RGB design and held-outs.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lightInteractionCases} from './room-light-fixtures.mjs';
import {captureStopControl} from './capture-stop.mjs';

export function cubeLightCases(seconds,{statusReferences=false}={}){
  assert.equal(typeof statusReferences,'boolean');
  const design=lightInteractionCases('pets',seconds);
  if(!statusReferences)return design.rows;
  return design.rows.filter(row=>!row.basis&&!(row.mask&1)).flatMap(row=>
    ['unknown','unavailable'].map(state=>({...row,id:row.id+'-'+state,reference_case:row.id,status:state,
      values:row.values.map(value=>value.channel==='lights.tall'?{...value,value:state}:value)})));
}

export async function exportCubeLightResponse(expectedScene,seconds=1.25,{statusReferences=false,signal}={}){
  assert.match(expectedScene,/^[0-9a-f]{64}$/);
  assert.ok(signal===undefined||signal instanceof AbortSignal);
  signal?.throwIfAborted();
  const cases=cubeLightCases(seconds,{statusReferences});
  const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
  await mkdir(parent,{recursive:true});
  const directory=await mkdtemp(join(parent,statusReferences?'lamp-cube-status-references-':'lamp-cube-response-'));
  return withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
    assert.equal(sceneSha256,expectedScene);
    const records=[];
    for(const row of cases){
      const bytes=await capture(row.values,seconds);
      const file=row.id+(statusReferences?'.rgba32':'.rgba16');
      await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
      records.push({...row,file,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')});
    }
    const manifest={schema:1,kind:statusReferences?'ambient-room-cube-status-reference-capture':'ambient-room-cube-light-response-capture',synthetic_fixture:true,
      complete:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
      region:statusReferences?{x:970,y:488,width:106,height:33}:{x:300,y:420,width:210,height:90,face:5,face_size:1024},seconds,
      exposure:1.05,records,full_cycle_qualified:false,encoder_started:false,
      credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
    await writeFile(join(directory,'capture.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
    return {directory,frames:records.length,seconds,full_cycle_qualified:false,encoder_started:false};
  },{signal,lampStatusLayerScene:expectedScene,lampStatusCubeRegion:!statusReferences,lampStatusFloatRegion:statusReferences});
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const statusReferences=process.argv.at(-1)==='--status-references';
  const args=process.argv.slice(2,statusReferences?-1:undefined);
  assert.ok([1,2].includes(args.length),'Usage: export-lamp-cube-light-response.mjs SCENE_SHA256 [SECONDS] [--status-references]');
  const stop=captureStopControl();
  try{
    console.log(JSON.stringify(await exportCubeLightResponse(args[0],args.length===2?Number(args[1]):1.25,{statusReferences,signal:stop.signal})));
  }catch(error){
    if(!stop.signal.aborted||error.name!=='AbortError')throw error;
    console.log(JSON.stringify({interrupted:true,signal:stop.reason,browser_cleanup_completed:true}));
    process.exitCode=stop.reason==='SIGINT'?130:143;
  }finally{stop.dispose();}
}
