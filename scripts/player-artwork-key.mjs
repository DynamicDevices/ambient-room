// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import {validatedPlayerSnapshot} from '../public/room-player-display.js';

// Current artwork has no sub-second progress animation. No measured EQ is
// discarded: prepared images refuse levels and need a separate dynamic layer.
export function playerArtworkKey(value,cheerlightsColor=null){
  const snapshot=validatedPlayerSnapshot(value);
  if(snapshot.levels!==null)throw new TypeError('Prepared artwork cannot replace measured EQ');
  if(cheerlightsColor!==null&&(typeof cheerlightsColor!=='string'||!/^#[0-9a-f]{6}$/i.test(cheerlightsColor)))throw new TypeError('Validated colour required');
  const tracks=snapshot.tracks.map(({id,title,durationSeconds})=>{
    const frames=Math.round(durationSeconds*48000);
    if(frames<48000||frames>120*48000||Math.abs(frames-durationSeconds*48000)>1e-6)throw new TypeError('Exact bounded native track frames required');
    return [id,title,frames];
  });
  return JSON.stringify([1,tracks,snapshot.index,snapshot.elapsedSeconds===null?null:Math.floor(snapshot.elapsedSeconds),
    snapshot.status,snapshot.transitionTitle,cheerlightsColor?.toLowerCase()??null]);
}
