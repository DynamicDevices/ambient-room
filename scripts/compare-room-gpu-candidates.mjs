// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Finite synthetic full-frame comparison, not live/cycle qualification.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {originalRoomFixture} from './room-export-fixtures.mjs';

assert.equal(process.argv.length,5,'Usage: compare-room-gpu-candidates.mjs BASELINE_BUNDLE CANDIDATE_BUNDLE PRIVATE_OUTPUT_PARENT');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const baseline=await readFile(process.argv[2]),candidate=await readFile(process.argv[3]);
const directory=await mkdtemp(join(process.argv[4],'room-gpu-pixel-comparison-'));
const cases=[['pets',0],['pets',3.2],['pets',6.5],['pets',12],['race',9.75],
  ['still',0],['still',1],['still-lamp-off',2],['still-lamp-off',3],['still',4]];
function fixture(mode){
  const records=originalRoomFixture(mode==='race'?'race':'pets');
  if(!mode.startsWith('still'))return records;
  const overrides={'panda.presence':'absent','riley.presence':'absent','scalextric.mode':'off',
    'printers.a1':'idle','printers.h2c':'idle','heating.demand':'off','outside.time':'day','outside.weather':'clear',
    'lights.tall':mode==='still-lamp-off'?'off':'on'};
  return records.map(row=>{
    const result={...row,value:overrides[row.channel]??row.value};
    if(row.channel.startsWith('printers.'))delete result.progress;
    return result;
  });
}
const reference=new Map(),reports=[];let backend;
await withOfflineRoomCapture(async({capture,graphics})=>{
  backend=graphics;
  for(const [index,[mode,seconds]] of cases.entries())reference.set(index,await capture(fixture(mode),seconds));
},{sceneBundle:baseline});
await withOfflineRoomCapture(async({capture,graphics})=>{
  assert.deepEqual(graphics,backend,'Same actual graphics backend required');
  for(const [index,[mode,seconds]] of cases.entries()){
    const original=reference.get(index),bytes=await capture(fixture(mode),seconds);
    assert.equal(bytes.length,original.length);assert.equal(bytes.length,1920*1080*4*2);
    let changedBytes=0,changedComponents=0;const firstDifferences=[];
    for(let offset=0;offset<bytes.length;offset+=2){
      const before=original.readUInt16LE(offset),after=bytes.readUInt16LE(offset);
      if(before===after)continue;
      changedComponents++;changedBytes+=(bytes[offset]!==original[offset])+(bytes[offset+1]!==original[offset+1]);
      if(firstDifferences.length<16){const component=offset/2,pixel=Math.floor(component/4);
        firstDifferences.push({x:pixel%1920,y:Math.floor(pixel/1920),channel:component%4,before_half:before,after_half:after});}
    }
    const files=changedBytes?{baseline:`${index}-baseline.rgba16`,candidate:`${index}-candidate.rgba16`}:null;
    if(files)for(const [name,data] of [[files.baseline,original],[files.candidate,bytes]])await writeFile(join(directory,name),data,{flag:'wx',mode:0o600});
    reports.push({index,mode,seconds,baseline_sha256:sha(original),candidate_sha256:sha(bytes),changed_bytes:changedBytes,changed_components:changedComponents,first_differences:firstDifferences,files});
    reference.delete(index);
  }
},{sceneBundle:candidate});
const report={kind:'ambient-room-sampled-gpu-pixel-comparison',baseline_sha256:sha(baseline),candidate_sha256:sha(candidate),graphics:backend,
  cases:reports,byte_identical:reports.every(row=>row.changed_bytes===0),synthetic_inputs:true,full_cycle_qualified:false,live_qualified:false};
await writeFile(join(directory,'comparison.json'),JSON.stringify(report),{flag:'wx',mode:0o600});
console.log(JSON.stringify({directory,byte_identical:report.byte_identical,cases:reports.map(({index,mode,seconds,changed_bytes,changed_components})=>({index,mode,seconds,changed_bytes,changed_components}))}));
