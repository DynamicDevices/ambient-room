// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Four finite synthetic contexts. No runtime admission or source-guard changes.
import assert from 'node:assert/strict';
import {open,mkdtemp,writeFile,readFile} from 'node:fs/promises';
import {constants} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {monitorProjectionPartition} from './monitor-projection-partition.mjs';

const args=process.argv.slice(2);
assert.equal(args.length,2,'Usage: export-room-monitor-contexts.mjs QUALIFIED_PREPARED_SAMPLING_ROOT PRIVATE_OUTPUT_PARENT');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
async function bounded(path,limit,exact=null){
  const file=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW);
  try{
    const stat=await file.stat();assert.ok(stat.isFile()&&stat.size<=limit&&(exact===null||stat.size===exact));
    const bytes=Buffer.alloc(stat.size+1),{bytesRead}=await file.read(bytes,0,bytes.length,0);
    assert.equal(bytesRead,stat.size);return bytes.subarray(0,bytesRead);
  }finally{await file.close();}
}
const original=JSON.parse(await bounded(join(args[0],'sampling.json'),16384));
assert.equal(original.kind,'ambient-room-monitor-sampling-experiment');
assert.equal(original.complete,true);assert.equal(original.synthetic_fixture,true);
assert.equal(original.artwork_origin,'original-source-prepared-bytes');assert.equal(original.mip_mode,'canonical');
const player=original.records.find(row=>row.kind==='player');
assert.equal(player.original_rgba_file,'player-original.rgba8');
const rgba=await bounded(join(args[0],player.original_rgba_file),640*360*4,640*360*4);
assert.equal(sha(rgba),player.original_rgba_sha256);
const png=await bounded(join(args[0],'player-texture.png'),640*360*4);
assert.equal(sha(png),player.texture_sha256);
// The original source itself is pinned, not rebuilt from possibly newer files.
const bundle=await readFile(join(args[0],'room3d.bundle.js'));
assert.equal(sha(bundle),original.scene_sha256);
const playerSource=await readFile(join(args[0],'room-player-display.js'));
assert.equal(sha(playerSource),original.player_source_sha256);
const root=await mkdtemp(join(args[1],'monitor-contexts-'));
const cases=[{seconds:0,mask:0},{seconds:6,mask:0},{seconds:9,mask:15},{seconds:11.5,mask:15}];
const controller=new AbortController();
// Same existing150s cooperative offline capture contract; no unbounded browser.
const timer=setTimeout(()=>controller.abort(new Error('finite monitor context capture expired')),150000);
try{
  const result=await withOfflineRoomCapture(async captureApi=>{
    const {capture,captureMonitorCube,capturePreparedMonitor,captureMonitorTransfer,
      captureMonitorWeights,sceneSha256,captureSha256,graphics}=captureApi;
    assert.equal(sceneSha256,original.scene_sha256);
    const directories=[];
    for(let index=0;index<cases.length;index++){
      const {seconds,mask}=cases[index];
      const channels=['lights.tall','lights.small','lights.soldering','lights.ceiling'];
      const values=original.values.map(row=>channels.includes(row.channel)
        ?{...row,value:(mask&(1<<channels.indexOf(row.channel)))?'on':'off'}:{...row});
      const directory=await mkdtemp(join(root,`case-${index}-`));
      const before=sha(await capture(values,seconds));
      const records=[];
      for(const kind of ['black','white','uv','lod','player']){
        const bytes=kind==='player'
          ?await capturePreparedMonitor(values,seconds,rgba,{mipMode:'canonical',cube:true})
          :(await captureMonitorCube(values,seconds,kind,null)).bytes;
        const record={kind,file:kind+'.rgba16',sha256:sha(bytes)};
        await writeFile(join(directory,record.file),bytes,{flag:'wx',mode:0o600});
        if(kind==='player'){
          const spherical=await capturePreparedMonitor(values,seconds,rgba,{mipMode:'canonical'});
          Object.assign(record,{spherical_file:'player-spherical.rgba16',spherical_sha256:sha(spherical),
            original_rgba_file:'player-original.rgba8',original_rgba_sha256:sha(rgba),texture_sha256:sha(png)});
          await writeFile(join(directory,record.spherical_file),spherical,{flag:'wx',mode:0o600});
          await writeFile(join(directory,record.original_rgba_file),rgba,{flag:'wx',mode:0o600});
          await writeFile(join(directory,'player-texture.png'),png,{flag:'wx',mode:0o600});
        }
        records.push(record);
      }
      const transfer=Buffer.from(JSON.stringify(await captureMonitorTransfer()));
      const rawWeights=await captureMonitorWeights(values,seconds);
      const {bytes:weights,method:projectionMethod}=monitorProjectionPartition(rawWeights);
      await writeFile(join(directory,'transfer.json'),transfer,{flag:'wx',mode:0o600});
      await writeFile(join(directory,'projection-original.weights32'),rawWeights,{flag:'wx',mode:0o600});
      await writeFile(join(directory,'projection.weights32'),weights,{flag:'wx',mode:0o600});
      await writeFile(join(directory,'room-player-display.js'),playerSource,{flag:'wx',mode:0o600});
      await writeFile(join(directory,'room3d.bundle.js'),bundle,{flag:'wx',mode:0o600});
      assert.equal(sha(await capture(values,seconds)),before,'Probe material was not restored');
      const manifest={...original,scene_sha256:sceneSha256,capture_sha256:captureSha256,graphics,
        profile:`context-probe-${index}`,seconds,values,held_playback:null,records,
        projection:{file:'projection.weights32',sha256:sha(weights),x:468,y:530,width:74,height:48,face:1,
          derivation:{method:projectionMethod,original_file:'projection-original.weights32',original_sha256:sha(rawWeights)}},
        transfer:{file:'transfer.json',sha256:sha(transfer)},materials_restored:true,
        native_sampler_qualified:false,encoder_started:false,live_acceptance:false};
      const raw=Buffer.from(JSON.stringify(manifest));
      await writeFile(join(directory,'sampling.json'),raw,{flag:'wx',mode:0o600});
      directories.push({directory,seconds,mask,manifest_sha256:sha(raw)});
      console.log(JSON.stringify({phase:'monitor-context-captured',index,seconds,mask}));
    }
    const summary={schema:1,kind:'ambient-room-monitor-context-probe',synthetic_fixture:true,
      complete:true,scene_sha256:sceneSha256,directories,native_qualified:false,live_acceptance:false};
    await writeFile(join(root,'contexts.json'),JSON.stringify(summary),{flag:'wx',mode:0o600});
    return {root,contexts:directories.length,complete:true,native_qualified:false};
  },{sceneBundle:bundle,signal:controller.signal});
  console.log(JSON.stringify(result));
}finally{clearTimeout(timer);}
