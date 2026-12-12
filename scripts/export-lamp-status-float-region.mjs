// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Float32 diagnostic: no full-frame32-bit response or live renderer changes.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lampStatusCases} from './export-lamp-status-proof.mjs';
import {STATUS_COVERAGE_CONTEXTS} from './export-lamp-status-coverage.mjs';

export async function exportStatusFloatRegion(expectedScene,{cubeRegion=false}={}){
  assert.match(expectedScene,/^[0-9a-f]{64}$/);
  assert.equal(typeof cubeRegion,'boolean');
  const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
  await mkdir(parent,{recursive:true});
  const directory=await mkdtemp(join(parent,cubeRegion?'lamp-status-cube-region-':'lamp-status-float-region-'));
  return withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
    assert.equal(sceneSha256,expectedScene);
    const records=[];
    for(const context of STATUS_COVERAGE_CONTEXTS){
      for(const row of lampStatusCases(context)){
        for(const kind of row.state==='off'?['full']:['full','layer']){
          const bytes=await capture(row.values,context.seconds,kind==='layer'?'lampStatus':null);
          const file=context.id+'-'+row.state+'-'+kind+(cubeRegion?'.rgba16':'.rgba32');
          await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
          records.push({context:context.id,seconds:context.seconds,mask:context.mask,color:context.color,
            state:row.state,kind,values:row.values,file,bytes:bytes.length,
            sha256:createHash('sha256').update(bytes).digest('hex')});
        }
        console.log(JSON.stringify({phase:'float-region-captured',context:context.id,state:row.state}));
      }
    }
    const manifest={schema:1,kind:cubeRegion?'ambient-room-status-cube-region-diagnostic':'ambient-room-status-float-region-diagnostic',synthetic_fixture:true,
      complete:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
      region:cubeRegion?{x:300,y:420,width:210,height:90,face:5,face_size:1024}:{x:970,y:488,width:106,height:33},exposure:1.05,records,
      compositor_qualified:false,full_frame_qualified:false,encoder_started:false,live_acceptance:false,
      credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
    await writeFile(join(directory,'region.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
    return {directory,frames:records.length,capture_sha256:captureSha256,
      compositor_qualified:false,full_frame_qualified:false,encoder_started:false};
  },{lampStatusLayerScene:expectedScene,lampStatusFloatRegion:!cubeRegion,lampStatusCubeRegion:cubeRegion});
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  assert.ok(process.argv.length===3||process.argv.length===4&&process.argv[3]==='--cube-region','Usage: export-lamp-status-float-region.mjs SCENE_SHA256 [--cube-region]');
  console.log(JSON.stringify(await exportStatusFloatRegion(process.argv[2],{cubeRegion:process.argv.length===4})));
}
