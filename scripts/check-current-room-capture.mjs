// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Current-source reference smoke check only, not a whole-cycle/encoder gate.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {originalRoomFixture} from './room-export-fixtures.mjs';
import {captureStopControl} from './capture-stop.mjs';

assert.equal(process.argv.length,3,'Provide one NEW private reference directory');
const root=resolve(process.argv[2]),digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const baselineFile=new URL('../public/room3d.bundle.js',import.meta.url);
const baseline=digest(await readFile(baselineFile));
const built=await build({entryPoints:[new URL('../public/room3d.js',import.meta.url).pathname],
  bundle:true,format:'esm',write:false,legalComments:'linked',outfile:'room3d.bundle.js'});
const candidate=built.outputFiles.find(file=>file.path.endsWith('/room3d.bundle.js')).contents;
assert.notEqual(digest(candidate),baseline,'Expected changed current-source artwork');
await mkdir(root,{mode:0o700});
for(const file of built.outputFiles)await writeFile(join(root,file.path.split('/').at(-1)),file.contents,{flag:'wx',mode:0o600});
const stop=captureStopControl();
try{
 const result=await withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
  assert.equal(sceneSha256,digest(candidate));assert.equal(captureSha256,sceneSha256);
  const pets=originalRoomFixture('pets');
  const cases=[
   {id:'pets-christmas',values:pets,seconds:0},
   {id:'pets-christmas-motion',values:pets,seconds:1},
   {id:'pets-no-christmas',values:pets.map(row=>row.channel==='christmas.mode'?{...row,value:'off'}:row),seconds:0},
   {id:'race',values:originalRoomFixture('race'),seconds:1},
   {id:'pets-repeat',values:pets,seconds:0},
  ];
  const records=[];
  for(const row of cases){
   const bytes=await capture(row.values,row.seconds),sha256=digest(bytes),file=row.id+'.rgba16';
   await writeFile(join(root,file),bytes,{flag:'wx',mode:0o600});
   records.push({...row,file,bytes:bytes.length,sha256});
   console.log(JSON.stringify({phase:'current-source-reference',id:row.id,sha256}));
  }
  assert.equal(records[0].sha256,records[4].sha256,'State/motion reversal must restore identical pixels');
  assert.notEqual(records[0].sha256,records[1].sha256,'Motion must change actual captured pixels');
  assert.notEqual(records[0].sha256,records[2].sha256,'Christmas mode must change actual captured pixels');
  assert.equal(digest(await readFile(baselineFile)),baseline,'Frozen capture bundle must remain unchanged');
  const manifest={schema:1,kind:'ambient-current-source-reference-smoke',complete:true,
   synthetic_fixture:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,
   frozen_bundle_sha256:baseline,frozen_bundle_unchanged:true,graphics,
   width:1920,height:1080,format:'linear-premultiplied-rgba16le',records,
   full_cycle_qualified:false,all_contexts_qualified:false,encoder_started:false,
   live_deployment:false,credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(root,'capture.json'),JSON.stringify(manifest,null,2),{flag:'wx',mode:0o600});
  return {directory:root,frames:records.length,sceneSha256,full_cycle_qualified:false,live_deployment:false};
 },{signal:stop.signal,sceneBundle:Buffer.from(candidate)});
 console.log(JSON.stringify(result));
}finally{stop.dispose();}
