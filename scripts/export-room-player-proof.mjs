// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite current-source reference only. No home feed, encoder or deployment.
import assert from 'node:assert/strict';
import {constants} from 'node:fs';
import {open,readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {ROOM_MAX_SNAPSHOT_BYTES} from '../public/room-contract.js';
import {validatedPlayerSnapshot} from '../public/room-player-display.js';
import {lightInteractionCases} from './room-light-fixtures.mjs';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';

assert.equal(process.argv.length,4,'Usage: export-room-player-proof.mjs PRIVATE_SNAPSHOT_JSON PRIVATE_OUTPUT_PARENT');
const input=await open(process.argv[2],constants.O_RDONLY|constants.O_NOFOLLOW);
let playback;
try{
  const stat=await input.stat();assert.ok(stat.isFile()&&stat.size<=ROOM_MAX_SNAPSHOT_BYTES);
  const bytes=Buffer.alloc(ROOM_MAX_SNAPSHOT_BYTES+1);
  const {bytesRead}=await input.read(bytes,0,bytes.length,0);
  assert.ok(bytesRead<=ROOM_MAX_SNAPSHOT_BYTES);
  playback=validatedPlayerSnapshot(JSON.parse(bytes.subarray(0,bytesRead).toString('utf8')));
}finally{await input.close();}
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const frozenUrl=new URL('../public/room3d.bundle.js',import.meta.url);
const frozen=sha(await readFile(frozenUrl));
const built=await build({entryPoints:[new URL('../public/room3d.js',import.meta.url).pathname],bundle:true,format:'esm',write:false,logLevel:'silent'});
const candidate=Buffer.from(built.outputFiles[0].contents);
assert.equal(sha(await readFile(frozenUrl)),frozen,'Frozen capture bundle changed');
const directory=await mkdtemp(join(process.argv[3],'player-spherical-'));
await writeFile(join(directory,'room3d.bundle.js'),candidate,{flag:'wx',mode:0o600});
const values=lightInteractionCases('pets',0).rows.find(row=>row.mask===15).values.map(row=>
  row.channel==='monitors.soldering'?{...row,value:'music'}:row);
const result=await withOfflineRoomCapture(async({capture,sceneSha256,captureSha256,graphics})=>{
  assert.equal(sceneSha256,sha(candidate));
  const records=[];
  for(const [id,snapshot] of [['unavailable',null],['playing',playback],['unavailable-restored',null]]){
    const bytes=await capture(values,0,null,snapshot);
    const hash=sha(bytes);records.push({id,sha256:hash});
    if(id!=='unavailable-restored')await writeFile(join(directory,id+'.rgba16'),bytes,{flag:'wx',mode:0o600});
    console.log(JSON.stringify({phase:'player-reference-captured',id,sha256:hash}));
  }
  assert.notEqual(records[0].sha256,records[1].sha256,'Player pixels did not change');
  assert.equal(records[0].sha256,records[2].sha256,'Prior playback leaked into unavailable capture');
  await assert.rejects(capture(values.map(row=>row.channel==='monitors.soldering'?{...row,value:'code'}:row),0,null,playback),/Playback artwork needs/);
  const manifest={schema:1,kind:'ambient-room-player-spherical-reference',synthetic_fixture:true,
    complete:true,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
    width:1920,height:1080,format:'linear-premultiplied-rgba16le',seconds:0,values,
    playback,records,unavailable_restored:true,nonmusic_preset_rejected:true,
    encoder_started:false,native_compositor_qualified:false,live_acceptance:false,
    credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(directory,'player.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
  return {directory,frames:records.length,unavailable_restored:true,encoder_started:false,live_acceptance:false};
},{sceneBundle:candidate});
assert.equal(sha(await readFile(frozenUrl)),frozen);
console.log(JSON.stringify(result));
