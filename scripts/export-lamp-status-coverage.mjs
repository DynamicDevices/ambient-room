// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite diagnostic only: separate coverage is not presumed composable.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lampStatusCases} from './export-lamp-status-proof.mjs';

export const STATUS_COVERAGE_CONTEXTS=Object.freeze([
  Object.freeze({id:'baseline',seconds:1.25,mask:0,color:'unknown'}),
  Object.freeze({id:'lighting',seconds:1.25,mask:14,color:'#83c5ff'}),
  Object.freeze({id:'motion',seconds:9.75,mask:0,color:'unknown'}),
]);

export async function exportStatusCoverage(expectedScene,expectedFullOff){
  assert.match(expectedScene,/^[0-9a-f]{64}$/);
  assert.match(expectedFullOff,/^[0-9a-f]{64}$/);
  const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
  await mkdir(parent,{recursive:true});
  const directory=await mkdtemp(join(parent,'lamp-status-coverage-'));
  return withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
    assert.equal(sceneSha256,expectedScene);
    const records=[];
    const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
    const baseline=lampStatusCases()[0];
    const full=await capture(baseline.values,1.25);
    assert.equal(digest(full),expectedFullOff,'Instrumentation changed the complete scene');
    for(const context of STATUS_COVERAGE_CONTEXTS){
      for(const row of lampStatusCases(context)){
        if(row.state==='off'&&context.id!=='baseline')continue;
        const bytes=await capture(row.values,context.seconds,'lampStatus');
        const file=context.id+'-'+row.state+'.rgba16';
        await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
        records.push({context:context.id,seconds:context.seconds,mask:context.mask,color:context.color,
          state:row.state,values:row.values,file,bytes:bytes.length,sha256:digest(bytes)});
        console.log(JSON.stringify({phase:'status-coverage-captured',context:context.id,state:row.state}));
      }
    }
    const result={schema:1,kind:'ambient-room-status-coverage-diagnostic',synthetic_fixture:true,
      complete:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
      unchanged_full_off_sha256:digest(full),width:1920,height:1080,exposure:1.05,records,
      compositor_qualified:false,encoder_started:false,live_acceptance:false,
      credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
    await writeFile(join(directory,'coverage.json'),JSON.stringify(result),{flag:'wx',mode:0o600});
    return {directory,frames:records.length,scene_sha256:sceneSha256,capture_sha256:captureSha256,
      unchanged_full_scene:true,compositor_qualified:false,encoder_started:false};
  },{lampStatusLayerScene:expectedScene});
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  assert.equal(process.argv.length,4,'Usage: export-lamp-status-coverage.mjs SCENE_SHA256 FULL_OFF_SHA256');
  console.log(JSON.stringify(await exportStatusCoverage(process.argv[2],process.argv[3])));
}
