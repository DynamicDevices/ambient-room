// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite offline actual browser encoding. No audio, network sender or live proof.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {originalRoomFixture} from './room-export-fixtures.mjs';

assert.equal(process.argv.length,4,'Usage: benchmark-room-video.mjs TIMING_BUNDLE PRIVATE_OUTPUT_PARENT');
const directory=await mkdtemp(join(process.argv[3],'room-browser-video-profile-'));
const still={'panda.presence':'absent','riley.presence':'absent','scalextric.mode':'off',
  'printers.a1':'idle','printers.h2c':'idle','heating.demand':'off','outside.time':'day','outside.weather':'clear'};
const summaries=[];
await withOfflineRoomCapture(async({encodeRoomVideo,sceneSha256,graphics})=>{
  for(const mode of ['still','moving']){
    const frames=Array.from({length:44},(_,index)=>({seconds:index/20,values:originalRoomFixture('pets').map(row=>{
      const record={...row,value:mode==='still'?(still[row.channel]??row.value):row.value};
      if(mode==='still'&&row.channel.startsWith('printers.'))delete record.progress;
      if(row.channel==='lights.tall'&&index>=24)record.value='off';
      return record;
    })}));
    const {bytes,report}=await encodeRoomVideo(frames,{warmupFrames:4});
    await writeFile(join(directory,mode+'.h264'),bytes,{flag:'wx',mode:0o600});
    await writeFile(join(directory,mode+'.json'),JSON.stringify({scene_sha256:sceneSha256,graphics,...report,live_qualified:false}),{flag:'wx',mode:0o600});
    const measured=report.rows.slice(report.warmup_frames),sum=key=>measured.reduce((total,row)=>total+row[key],0);
    summaries.push({mode,frames:report.frames,warmup_ms:report.warmup_ms,measured_frames:report.measured_frames,
      measured_wall_ms:report.measured_encode_and_draw_ms,measured_fps:report.measured_frames*1000/report.measured_encode_and_draw_ms,
      draw_ms:sum('render_ms'),frame_copy_ms:sum('frame_copy_ms'),submit_ms:sum('encode_submit_ms'),
      output_wait_ms:sum('output_wait_ms'),flush_ms:sum('flush_ms')+report.final_flush_ms,
      peak_in_flight:report.peak_in_flight,encoded_bytes:bytes.length,paced:false,audio:false});
  }
},{sceneBundle:await readFile(process.argv[2]),renderBenchmark:true});
await writeFile(join(directory,'summary.json'),JSON.stringify({summaries,live_qualified:false}),{flag:'wx',mode:0o600});
console.log(JSON.stringify({directory,summaries}));
