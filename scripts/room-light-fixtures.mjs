// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Capture design for a finite joint-light interaction diagnostic.
import {originalRoomFixture} from './room-export-fixtures.mjs';
import {ROOM_LOOP_SECONDS} from '../public/room-animation.js';
export const FIXTURE_LIGHTS=['lights.tall','lights.small','lights.soldering','lights.ceiling'];
export function lightInteractionCases(mode,seconds=mode==='race'?9.75:1.25){
  if(typeof seconds!=='number'||!Number.isFinite(seconds)||seconds<0||seconds>=ROOM_LOOP_SECONDS)throw Error('Finite phase within the animation cycle required');
  const active=originalRoomFixture(mode).map(row=>{
    if(mode==='race'&&row.channel==='wardrobe.door')return {...row,value:'closed'};
    if(mode==='race'&&row.channel==='outside.weather')return {...row,value:'storm'};
    return row;
  });
  const rows=[];
  const add=(id,mask,color,basis=true)=>rows.push({id,mask,color,basis});
  add('base',0,'#000000');
  for(let lamp=0;lamp<4;lamp++)add(`lamp-${lamp}`,1<<lamp,'#000000');
  const full=['#ff0000','#00ff00','#0000ff'],half=['#800000','#008000','#000080'];
  for(let rgb=0;rgb<3;rgb++){
    add(`full-${rgb}`,0,full[rgb]);add(`half-${rgb}`,0,half[rgb]);
    for(let lamp=0;lamp<4;lamp++)add(`cross-${lamp}-${rgb}`,1<<lamp,full[rgb]);
  }
  // Unknown has neutral unlit albedo, not black active colour. It needs its
  // own background/light basis; never interpolate it from a prior live colour.
  add('unknown-base',0,'unknown');
  for(let lamp=0;lamp<4;lamp++)add(`unknown-lamp-${lamp}`,1<<lamp,'unknown');
  const colors=['#ffffff','#83c5ff','#b34cd9','#ffb76b','#44dbac','#808080','#00ff80','#cbaa37'];
  for(const [index,mask]of[0,1,2,4,8,5,10,15].entries())add(`held-${index}`,mask,colors[index],false);
  for(const [index,mask]of[15,5,10,3].entries())add(`held-unknown-${index}`,mask,'unknown',false);
  return {active,seconds,rows:rows.map(row=>({...row,values:active.map(record=>{
    const index=FIXTURE_LIGHTS.indexOf(record.channel);
    return {...record,...(index>=0?{value:row.mask&(1<<index)?'on':'off'}:record.channel==='cheerlights.color'?{value:row.color}:{})};
  })}))};
}
