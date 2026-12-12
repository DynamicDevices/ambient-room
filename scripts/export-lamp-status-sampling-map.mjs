// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Measure projection using a one-hot synthetic texel grid, not room colours.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lampStatusCases} from './export-lamp-status-proof.mjs';

export async function exportStatusSamplingMap(expectedScene){
  assert.match(expectedScene,/^[0-9a-f]{64}$/);
  const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
  await mkdir(parent,{recursive:true});
  const directory=await mkdtemp(join(parent,'lamp-status-sampling-map-'));
  return withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
    assert.equal(sceneSha256,expectedScene);
    const weights=await capture(lampStatusCases()[0].values,1.25);
    await writeFile(join(directory,'weights.rgba32'),weights,{flag:'wx',mode:0o600});
    const manifest={schema:1,kind:'ambient-room-status-sampling-map',synthetic_fixture:true,
      complete:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
      region:{x:970,y:488,width:106,height:33},cube:{face:5,size:1024},
      channels:['even-x-even-y','odd-x-even-y','even-x-odd-y','odd-x-odd-y'],
      file:'weights.rgba32',bytes:weights.length,sha256:createHash('sha256').update(weights).digest('hex'),
      room_colour_fitting:false,projection_qualified:false,encoder_started:false,
      credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
    await writeFile(join(directory,'sampling.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
    return {directory,bytes:weights.length,capture_sha256:captureSha256,room_colour_fitting:false,
      projection_qualified:false,encoder_started:false};
  },{lampStatusLayerScene:expectedScene,lampStatusFloatRegion:true,lampStatusSampleMap:true});
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  assert.equal(process.argv.length,3,'Usage: export-lamp-status-sampling-map.mjs SCENE_SHA256');
  console.log(JSON.stringify(await exportStatusSamplingMap(process.argv[2])));
}
