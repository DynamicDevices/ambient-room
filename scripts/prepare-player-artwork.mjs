// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite ahead-of-time artwork only; no audio playback, feed or encoder.
import assert from 'node:assert/strict';
import {open,readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {constants} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {playerSnapshot,validatedPlayerSnapshot} from '../public/room-player-display.js';
import {ROOM_MAX_SNAPSHOT_BYTES} from '../public/room-contract.js';
import {playerArtworkKey} from './player-artwork-key.mjs';
import {neutralPlayerBase} from './player-artwork-image.mjs';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';

assert.equal(process.argv.length,4,'Usage: prepare-player-artwork.mjs PRIVATE_NATIVE_SNAPSHOT_JSON PRIVATE_OUTPUT_PARENT');
const handle=await open(process.argv[2],constants.O_RDONLY|constants.O_NOFOLLOW);
let raw;
try{
  const stat=await handle.stat();assert.ok(stat.isFile()&&stat.size<=ROOM_MAX_SNAPSHOT_BYTES);
  const bytes=Buffer.alloc(ROOM_MAX_SNAPSHOT_BYTES+1),{bytesRead}=await handle.read(bytes,0,bytes.length,0);
  assert.ok(bytesRead<=ROOM_MAX_SNAPSHOT_BYTES);raw=JSON.parse(bytes.subarray(0,bytesRead).toString('utf8'));
}finally{await handle.close();}
const input=validatedPlayerSnapshot(raw);
const playlists=(Array.isArray(raw.mix)?raw.mix.map(source=>source.tracks):[input.tracks]).map(playlist=>
  playerSnapshot({playlist,positionSeconds:0,playing:true}).tracks);
assert.ok(playlists.length>0&&playlists.every(tracks=>tracks.length));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const frozenUrl=new URL('../public/room3d.bundle.js',import.meta.url),frozen=sha(await readFile(frozenUrl));
const built=await build({entryPoints:[new URL('../public/room3d.js',import.meta.url).pathname],bundle:true,format:'esm',write:false,logLevel:'silent'});
const candidate=Buffer.from(built.outputFiles[0].contents);
const directory=await mkdtemp(join(process.argv[3],'player-artwork-'));
const source=await readFile(new URL('../public/room-player-display.js',import.meta.url));
await writeFile(join(directory,'room-player-display.js'),source,{flag:'wx',mode:0o600});
await writeFile(join(directory,'room3d.bundle.js'),candidate,{flag:'wx',mode:0o600});
const result=await withOfflineRoomCapture(async({capturePlayerArtwork,playerSourceSha256,sceneSha256,graphics})=>{
  assert.equal(playerSourceSha256,sha(source));
  const records=[],seen=new Set();
  for(const [which,tracks]of playlists.entries()){
    const transitions=[null,...new Set(playlists.filter((_,index)=>index!==which).flatMap(rows=>rows.map(row=>row.title)))];
    for(let index=0;index<tracks.length;index++)for(let second=0;second<Math.ceil(tracks[index].durationSeconds);second++)for(const transitionTitle of transitions){
      const snapshot={tracks,index,elapsedSeconds:second,playing:true,status:'playing',levels:null,transitionTitle};
      const key=playerArtworkKey(snapshot);if(seen.has(key))continue;seen.add(key);
      const browser=await capturePlayerArtwork(snapshot),bytes=await neutralPlayerBase(browser),file=sha(Buffer.from(key))+'.png';
      await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
      await writeFile(join(directory,'browser-'+file),browser,{flag:'wx',mode:0o600});
      records.push({key,file,sha256:sha(bytes),bytes:bytes.length,browser_file:'browser-'+file,browser_sha256:sha(browser)});
    }
    console.log(JSON.stringify({phase:'playlist-artwork-prepared',playlist:which,images:records.length}));
  }
  const manifest={schema:1,kind:'ambient-room-prepared-player-artwork',prepared_only:true,
    player_source_sha256:playerSourceSha256,scene_sha256:sceneSha256,graphics,width:640,height:360,
    colour_policy:'neutral-only',indicator_preparation:'explicit neutral 10x6 slot at600,22; original PNG retained',records,encoder_started:false,live_acceptance:false,
    credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(directory,'artwork.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
  return {directory,images:records.length,prepared_only:true};
},{sceneBundle:candidate,playerArtwork:true});
assert.equal(sha(await readFile(frozenUrl)),frozen);console.log(JSON.stringify(result));
