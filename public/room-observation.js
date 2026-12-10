// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {LIVE_ROOM_CHANNELS,roomSource} from './room-contract.js';

// Transport owns validation and expiry. This projection never fills a missing
// observation with a plausible preview default or carries stale auxiliary data.
export function observedRoom(snapshot) {
  const result={schema:1,source:'observation',connected:snapshot?.connected===true,records:{}};
  for(const channel of Object.keys(LIVE_ROOM_CHANNELS)){
    const incoming=snapshot?.channels?.[channel];
    const usable=result.connected&&incoming?.fresh===true;
    const record=usable?{...incoming}:{channel,value:'unknown',source:roomSource(channel),fresh:false};
    result.records[channel]=record;
    const [group,key]=channel.split('.');
    (result[group]??={})[key]=record.value;
  }
  return result;
}

export function roomObservationLabel(state){
  const records=Object.values(state.records);
  const known=records.filter(record=>record.fresh&&!['unknown','unavailable'].includes(record.value)).length;
  const unknown=records.filter(record=>!record.fresh||record.value==='unknown').map(record=>record.channel);
  const unavailable=records.filter(record=>record.fresh&&record.value==='unavailable').map(record=>record.channel);
  return `${state.connected?'Live feed connected':'Live feed disconnected'} · ${known}/${records.length} known. `+
    'Read only; pets, modes and monitor presets are manual HA helpers, not sensed activity.'+
    (unknown.length?` Unknown: ${unknown.join(', ')}.`:'')+
    (unavailable.length?` Unavailable: ${unavailable.join(', ')}.`:'');
}
