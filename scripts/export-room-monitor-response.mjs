// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite solid-colour response experiment; NOT arbitrary texture qualification.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {lightInteractionCases} from './room-light-fixtures.mjs';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
assert.equal(process.argv.length,3,'Usage: export-room-monitor-response.mjs PRIVATE_OUTPUT_PARENT');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const frozenUrl=new URL('../public/room3d.bundle.js',import.meta.url),frozen=sha(await readFile(frozenUrl));
const built=await build({entryPoints:[new URL('../public/room3d.js',import.meta.url).pathname],bundle:true,format:'esm',write:false,logLevel:'silent'});
const candidate=Buffer.from(built.outputFiles[0].contents);
assert.equal(sha(await readFile(frozenUrl)),frozen);
const directory=await mkdtemp(join(process.argv[2],'monitor-response-'));
await writeFile(join(directory,'room3d.bundle.js'),candidate,{flag:'wx',mode:0o600});
const result=await withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
  const records=[];
  for(const mask of [0,15]){
    const values=lightInteractionCases('pets',0).rows.find(row=>row.mask===mask).values.map(row=>
      row.channel==='monitors.soldering'?{...row,value:'music'}:row);
    const initial=sha(await capture(values,0));
    for(const probe of ['black','white','red','green','blue','gray']){
      const bytes=await capture(values,0,null,null,probe),file=`${mask}-${probe}.rgba16`;
      await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
      records.push({mask,probe,file,sha256:sha(bytes)});
      console.log(JSON.stringify({phase:'monitor-response-captured',mask,probe}));
    }
    assert.equal(sha(await capture(values,0)),initial,'Probe texture leaked after restoration');
  }
  const manifest={schema:1,kind:'ambient-room-monitor-response-experiment',synthetic_fixture:true,
    complete:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
    width:1920,height:1080,format:'linear-premultiplied-rgba16le',seconds:0,records,
    maps_restored:true,arbitrary_texture_qualified:false,native_compositor_qualified:false,
    encoder_started:false,live_acceptance:false,credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(directory,'response.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
  return {directory,frames:records.length,maps_restored:true,live_acceptance:false};
},{sceneBundle:candidate});
assert.equal(sha(await readFile(frozenUrl)),frozen);
console.log(JSON.stringify(result));
