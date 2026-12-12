// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import {LIVE_ROOM_CHANNELS} from './room-contract.js';

// Conservative, source-specific OFFLINE room shadow key, not a general Three
// scene cache. Input is the validated effective observation after expiry. Any
// semantic record change invalidates; wire timestamps alone do not. Full colour
// rendering (including monitor contents and tree twinkle) still runs each frame.
export function roomShadowStateKey(state,seconds,doorPose){
  if(state?.source!=='observation'||!Number.isFinite(seconds)||seconds<0
      ||!Array.isArray(doorPose)||doorPose.length!==2||!doorPose.every(Number.isFinite))throw new TypeError('Effective room state, finite time and resolved door pose required');
  const rows=Object.keys(LIVE_ROOM_CHANNELS).map(channel=>{
    const record=state.records?.[channel];
    if(!record||record.channel!==channel)throw new TypeError('Complete effective room records required');
    return [record.value,record.progress??null,record.unit??null];
  });
  // Keep the entire shadow pass dynamic for any possible moving caster. Night
  // headlights, weather and heating are included conservatively even though
  // current effect meshes do not cast shadows. Wardrobe capture is immediate;
  // its resolved hinges above also bind unknown-state hold-last-pose behaviour.
  const moving=state.panda.presence==='present'||state.riley.presence==='present'
    ||state.scalextric.mode==='on'||Object.values(state.printers).includes('printing')
    ||state.heating.demand==='on'||['rain','storm'].includes(state.outside.weather)
    ||state.outside.time==='night';
  return JSON.stringify([rows,doorPose,moving?seconds:null]);
}
