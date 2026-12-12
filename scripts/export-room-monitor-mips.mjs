// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite synthetic GPU calibration; no screenshot, HA or stream connection.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {join,basename} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';

assert.ok(process.argv.length===3||process.argv.length===4,'Usage: export-room-monitor-mips.mjs PRIVATE_OUTPUT_PARENT [gpu|canonical]');
const mode=process.argv[3]??'gpu';assert.ok(['gpu','canonical'].includes(mode));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const frozenUrl=new URL('../public/room3d.bundle.js',import.meta.url),frozen=sha(await readFile(frozenUrl));
const built=await build({entryPoints:[new URL('../public/room3d.js',import.meta.url).pathname],bundle:true,format:'esm',write:false,
  legalComments:'linked',outfile:'room3d.bundle.js',logLevel:'silent'});
const candidate=Buffer.from(built.outputFiles.find(file=>file.path.endsWith('/room3d.bundle.js')).contents);
const directory=await mkdtemp(join(process.argv[2],'monitor-mips-'));
for(const file of built.outputFiles)await writeFile(join(directory,basename(file.path)),file.contents,{flag:'wx',mode:0o600});
const report=await withOfflineRoomCapture(async({captureMonitorTransfer,captureMonitorMip,sceneSha256,captureSha256,graphics})=>{
  const transfer=Buffer.from(JSON.stringify(await captureMonitorTransfer()));
  await writeFile(join(directory,'transfer.json'),transfer,{flag:'wx',mode:0o600});
  const records=[];
  for(const pattern of ['ramp','detail'])for(let level=0;level<=3;level++){
    const {bytes,canvasReadback}=await captureMonitorMip(pattern,level,mode),file=`${pattern}-${level}.rgba32`;
    await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
    records.push({pattern,level,width:640/(2**level),height:360/(2**level),file,sha256:sha(bytes),canvas_readback:canvasReadback});
  }
  const manifest={schema:1,kind:'ambient-room-monitor-mip-calibration',synthetic_fixture:true,complete:true,
    scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,mip_mode:mode,records,transfer:{file:'transfer.json',sha256:sha(transfer)},
    native_sampler_qualified:false,live_acceptance:false,credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
  await writeFile(join(directory,'mips.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
  return {directory,complete:true,probes:records.length,native_sampler_qualified:false};
},{sceneBundle:candidate});
assert.equal(sha(await readFile(frozenUrl)),frozen);console.log(JSON.stringify(report));
