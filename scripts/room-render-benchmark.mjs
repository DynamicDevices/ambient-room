// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import {originalRoomFixture} from './room-export-fixtures.mjs';
import {LIVE_ROOM_CHANNELS,roomSnapshot} from '../public/room-contract.js';

const marker='window.__ambientRoomCapture=Object.freeze({';
export const benchmarkHook=`benchmarkFrame(snapshot,seconds){
  const descriptor=Object.getOwnPropertyDescriptor(canvas,'toDataURL');
  const autoReset=renderer.info.autoReset;
  try{
    // Measure real completed GPU drawing, not PNG export. No settings,
    // renderer geometry, shaders, shadows or security controls are changed.
    Object.defineProperty(canvas,'toDataURL',{configurable:true,value:()=>null});
    renderer.info.autoReset=false;renderer.info.reset();
    const started=performance.now();this.render(snapshot,seconds,null,false);
    renderer.getContext().finish();
    return {width:profile.width,height:profile.height,ms:performance.now()-started,
      calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,points:renderer.info.render.points};
  }finally{
    renderer.info.autoReset=autoReset;
    if(descriptor)Object.defineProperty(canvas,'toDataURL',descriptor);
    else delete canvas.toDataURL;
  }
},`;
export function withRenderBenchmark(source,faceSize=1024){
  assert.equal(typeof source,'string');assert.equal(source.split(marker).length,2,'Exact offline capture hook required');
  assert.ok([512,1024].includes(faceSize),'Explicit512/1024 sampling comparison only');
  let candidate=source.replace(marker,marker+benchmarkHook);
  if(faceSize===512){
    const profile='faceSize:capturePreview?128:1024';
    assert.equal(source.split(profile).length,2,'Exact capture profile required');
    candidate=candidate.replace(profile,'faceSize:capturePreview?128:512');
  }
  return candidate;
}

export function benchmarkValues(index){
  assert.ok(Number.isInteger(index)&&index>=0&&index<320,'One exact320-frame cycle required');
  const step=Math.floor(index/20);
  const values=originalRoomFixture(index<160?'pets':'race').map(row=>{
    let value=row.value,progress=row.progress,unit=row.unit;
    if(row.channel.startsWith('lights.'))value=['on','off','unknown','unavailable'][(step+row.channel.length)%4];
    else if(row.channel.startsWith('monitors.'))value=LIVE_ROOM_CHANNELS[row.channel][step%LIVE_ROOM_CHANNELS[row.channel].length];
    else if(row.channel==='outside.time')value=['day','dusk','night','unknown'][step%4];
    else if(row.channel==='outside.weather')value=['clear','cloud','rain','storm','unknown'][step%5];
    else if(row.channel.startsWith('printers.')){value=['printing','paused','complete','fault','unknown','unavailable'][step%6];progress=value==='printing'?index/319*100:value==='complete'?100:undefined;}
    else if(row.channel.endsWith('.presence'))value=['present','absent','unknown'][step%3];
    else if(row.channel==='christmas.mode')value=step%3?'on':'off';
    else if(row.channel==='wardrobe.door')value=step%2?'open':'closed';
    else if(row.channel==='heating.demand')value=['on','off','unknown','unavailable'][step%4];
    else if(row.channel==='heating.temperature'){value=18+(index%30)/10;unit='C';}
    else if(row.channel==='cheerlights.color')value=['#ff0000','#00ff00','#0000ff','#ccaa88','unknown'][step%5];
    const record={schema:row.schema,channel:row.channel,source:row.source,value};
    if(progress!==undefined)record.progress=progress;if(unit!==undefined)record.unit=unit;return record;
  });
  const now=1796958000000;
  assert.ok(roomSnapshot({schema:1,records:values.map(row=>({...row,observed_at:'2026-12-11T03:00:00.000Z',expires_at:now+90000}))},now));
  return values;
}
