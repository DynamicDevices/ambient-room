// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite raw cube texel diagnostics; no encoder, home feed or live qualification.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile,open} from 'node:fs/promises';
import {constants} from 'node:fs';
import {join,isAbsolute} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {drawRoomPlayer,validatedPlayerSnapshot} from '../public/room-player-display.js';
import {createCanvas} from '@napi-rs/canvas';
import {ROOM_MAX_SNAPSHOT_BYTES} from '../public/room-contract.js';
import {monitorFixture} from './room-monitor-fixtures.mjs';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {frozenSamplingSource,samplingBundleBytes} from './monitor-sampling-source.mjs';
import {monitorProjectionPartition} from './monitor-projection-partition.mjs';
const args=process.argv.slice(2),preparedMode=args.at(-1)==='--prepared-artwork'?'gpu':args.at(-1)==='--canonical-artwork'?'canonical':null;
if(preparedMode!==null)args.pop();
let frozenBundle=null;
if(args.includes('--scene-bundle')){
  const index=args.indexOf('--scene-bundle');
  assert.ok(index>=2&&index+2===args.length,'Place --scene-bundle ABSOLUTE_PATH after positional arguments and before artwork mode');
  frozenBundle=args[index+1];assert.ok(isAbsolute(frozenBundle),'Frozen scene bundle must be an absolute path');
  args.splice(index,2);
}
assert.ok(args.length>=2&&args.length<=4,'Usage: export-room-monitor-sampling.mjs PRIVATE_SNAPSHOT_JSON PRIVATE_OUTPUT_PARENT [SECOND_PRIVATE_SNAPSHOT_JSON [baseline|lit|race]] [--scene-bundle ABSOLUTE_PATH] [--prepared-artwork|--canonical-artwork]');
const {profile,seconds,values}=monitorFixture(args[3]??'baseline');
const input=await open(args[0],constants.O_RDONLY|constants.O_NOFOLLOW);
let playback;
try{
  const stat=await input.stat();assert.ok(stat.isFile()&&stat.size<=ROOM_MAX_SNAPSHOT_BYTES);
  const raw=Buffer.alloc(ROOM_MAX_SNAPSHOT_BYTES+1),{bytesRead}=await input.read(raw,0,raw.length,0);
  assert.ok(bytesRead<=ROOM_MAX_SNAPSHOT_BYTES);
  playback=validatedPlayerSnapshot(JSON.parse(raw.subarray(0,bytesRead).toString('utf8')));
}finally{await input.close();}
let heldPlayback=null;
if(args[2]){
  const held=await open(args[2],constants.O_RDONLY|constants.O_NOFOLLOW);
  try{
    const stat=await held.stat();assert.ok(stat.isFile()&&stat.size<=ROOM_MAX_SNAPSHOT_BYTES);
    const bytes=Buffer.alloc(ROOM_MAX_SNAPSHOT_BYTES+1),{bytesRead}=await held.read(bytes,0,bytes.length,0);
    assert.ok(bytesRead<=ROOM_MAX_SNAPSHOT_BYTES);
    heldPlayback=validatedPlayerSnapshot(JSON.parse(bytes.subarray(0,bytesRead).toString('utf8')));
  }finally{await held.close();}
}
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const frozenUrl=new URL('../public/room3d.bundle.js',import.meta.url),frozen=sha(await readFile(frozenUrl));
let built;
if(frozenBundle===null){
  built=await build({entryPoints:[new URL('../public/room3d.js',import.meta.url).pathname],bundle:true,format:'esm',write:false,
    legalComments:'linked',outfile:'room3d.bundle.js',logLevel:'silent'});
}else{
  built={outputFiles:await frozenSamplingSource(frozenBundle)};
}
const candidate=samplingBundleBytes(built.outputFiles);
assert.equal(sha(await readFile(frozenUrl)),frozen);
const directory=await mkdtemp(join(args[1],'monitor-sampling-'));
const playerSource=preparedMode===null?null:await readFile(new URL('../public/room-player-display.js',import.meta.url));
if(playerSource!==null)await writeFile(join(directory,'room-player-display.js'),playerSource,{flag:'wx',mode:0o600});
// Match the corrected-room capture build, including its linked licence file.
for(const file of built.outputFiles)await writeFile(join(directory,file.path.split('/').at(-1)),file.contents,{flag:'wx',mode:0o600});
const result=await withOfflineRoomCapture(async({capture,capturePreparedMonitor,captureMonitorCube,captureMonitorTransfer,captureMonitorWeights,sceneSha256,captureSha256,graphics})=>{
  const before=sha(await capture(values,seconds)),records=[];
  const transfer=Buffer.from(JSON.stringify(await captureMonitorTransfer()));
  await writeFile(join(directory,'transfer.json'),transfer,{flag:'wx',mode:0o600});
  const rawWeights=await captureMonitorWeights(values,seconds);
  const {bytes:weights,method:projectionMethod}=monitorProjectionPartition(rawWeights);
  await writeFile(join(directory,'projection-original.weights32'),rawWeights,{flag:'wx',mode:0o600});
  await writeFile(join(directory,'projection.weights32'),weights,{flag:'wx',mode:0o600});
  for(const kind of ['black','white','uv','lod','player',...(heldPlayback?['player-held']:[])]){
    let bytes,texturePng,rgba=null;
    const snapshot=kind==='player'?playback:kind==='player-held'?heldPlayback:null;
    if(preparedMode!==null&&snapshot!==null){
      // Draw the same original player source in the pinned local canvas library.
      // Keep these original pixels; no browser output or private screen is read.
      const canvas=createCanvas(640,360),context=canvas.getContext('2d');
      const colour=values.find(row=>row.channel==='cheerlights.color')?.value;
      drawRoomPlayer(context,snapshot,{cheerlightsColor:typeof colour==='string'&&/^#[0-9a-f]{6}$/i.test(colour)?colour:null});
      rgba=Buffer.from(context.getImageData(0,0,640,360).data);texturePng=canvas.toDataURL('image/png');
      bytes=await capturePreparedMonitor(values,seconds,rgba,{mipMode:preparedMode,cube:true});
    }else({bytes,texturePng}=await captureMonitorCube(values,seconds,kind==='player-held'?'player':kind,snapshot));
    const file=kind+'.rgba16';await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
    const record={kind,file,sha256:sha(bytes)};records.push(record);
    if(texturePng){
      assert.match(texturePng,/^data:image\/png;base64,/);
      const texture=Buffer.from(texturePng.split(',')[1],'base64');record.texture_sha256=sha(texture);
      await writeFile(join(directory,kind+'-texture.png'),texture,{flag:'wx',mode:0o600});
      if(rgba!==null){
        record.original_rgba_file=kind+'-original.rgba8';record.original_rgba_sha256=sha(rgba);
        await writeFile(join(directory,record.original_rgba_file),rgba,{flag:'wx',mode:0o600});
      }
      const reference=rgba===null?await capture(values,seconds,null,snapshot):await capturePreparedMonitor(values,seconds,rgba,{mipMode:preparedMode});
      record.spherical_file=kind+'-spherical.rgba16';record.spherical_sha256=sha(reference);
      await writeFile(join(directory,record.spherical_file),reference,{flag:'wx',mode:0o600});
    }
    console.log(JSON.stringify({phase:'monitor-sampling-captured',kind}));
  }
  assert.equal(sha(await capture(values,seconds)),before,'Probe material was not restored');
  if(playerSource!==null)assert.equal(sha(await readFile(new URL('../public/room-player-display.js',import.meta.url))),sha(playerSource),'Prepared artwork source changed during capture');
  const manifest={schema:1,kind:'ambient-room-monitor-sampling-experiment',synthetic_fixture:true,complete:true,
    scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,face:1,width:1024,height:1024,
    profile,seconds,values,playback,held_playback:heldPlayback,records,
    artwork_origin:preparedMode===null?'browser-canvas-export':'original-source-prepared-bytes',mip_mode:preparedMode??'gpu',
    ...(preparedMode===null?{}:{player_source_sha256:sha(playerSource),normal_browser_artwork_qualified:false}),
    projection:{file:'projection.weights32',sha256:sha(weights),x:468,y:530,width:74,height:48,face:1,
      derivation:{method:projectionMethod,original_file:'projection-original.weights32',original_sha256:sha(rawWeights)}},
    transfer:{file:'transfer.json',sha256:sha(transfer)},materials_restored:true,native_sampler_qualified:false,
    encoder_started:false,live_acceptance:false,credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(directory,'sampling.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
  return {directory,frames:records.length,materials_restored:true,native_sampler_qualified:false};
},{sceneBundle:candidate});
assert.equal(sha(await readFile(frozenUrl)),frozen);console.log(JSON.stringify(result));
