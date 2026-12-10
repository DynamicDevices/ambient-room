// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Shared, bounded wire vocabulary. Contains no household entity identifiers.
import {ROOM_CHANNELS} from './room-state.js';

export const ROOM_MAX_AGE=90000;
export const ROOM_MAX_RECORD_BYTES=1024;
export const ROOM_MAX_SNAPSHOT_BYTES=16384;
const unknown=['unknown','unavailable'];
const channels=Object.fromEntries(Object.entries(ROOM_CHANNELS).map(([name,values])=>[name,Object.freeze([...new Set([...values,...unknown])])]));
channels['heating.temperature']=Object.freeze(unknown);
channels['cheerlights.color']=Object.freeze(unknown);
export const LIVE_ROOM_CHANNELS=Object.freeze(channels);
const own=(value,key)=>Object.hasOwn(value,key);
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value)
  &&[Object.prototype,null].includes(Object.getPrototypeOf(value));
const bytes=value=>new TextEncoder().encode(JSON.stringify(value)).length;
const allowedFields=new Set(['schema','channel','value','source','observed_at','expires_at','progress','unit']);
const manual=new Set(['monitors.working','monitors.soldering','panda.presence','riley.presence','christmas.mode','wardrobe.door','scalextric.mode']);
export const roomSource=channel=>manual.has(channel)?'manual-helper':channel==='cheerlights.color'?'cheerlights':'ha';

export function roomTopic(channel){
  if(!own(LIVE_ROOM_CHANNELS,channel))throw new TypeError('Unknown room channel');
  return 'dd/ambient-room/v1/'+channel.replace('.', '/')+'/state';
}

// Validate the full raw record, not a projection which could hide extra fields.
// This function never fetches a URL, executes content or changes a room/device.
export function roomRecord(value,now=Date.now()){
  if(!Number.isFinite(now)||!object(value)||Object.keys(value).some(key=>!allowedFields.has(key))
    ||value.schema!==1||!own(LIVE_ROOM_CHANNELS,value.channel)
    ||value.source!==roomSource(value.channel))return null;
  try{if(bytes(value)>ROOM_MAX_RECORD_BYTES)return null;}catch{return null;}
  const at=typeof value.observed_at==='string'?Date.parse(value.observed_at):NaN;
  if(!Number.isFinite(at)||new Date(at).toISOString()!==value.observed_at
    ||at>now+5000||value.expires_at!==at+ROOM_MAX_AGE)return null;
  const temperature=value.channel==='heating.temperature';
  const color=value.channel==='cheerlights.color';
  const numeric=typeof value.value==='number'&&Number.isFinite(value.value);
  const valid=temperature?numeric||unknown.includes(value.value)
    :color?(typeof value.value==='string'&&/^#[a-fA-F0-9]{6}$/.test(value.value))||unknown.includes(value.value)
    :LIVE_ROOM_CHANNELS[value.channel].includes(value.value);
  if(!valid)return null;
  if(own(value,'unit')&&(!temperature||!['C','F'].includes(value.unit)))return null;
  if(temperature&&numeric&&!own(value,'unit'))return null;
  if(own(value,'progress')&&(!value.channel.startsWith('printers.')
    ||!Number.isFinite(value.progress)||value.progress<0||value.progress>100))return null;
  return {...value};
}

export function roomSnapshot(value,now=Date.now()){
  if(!object(value)||Object.keys(value).some(key=>!['schema','records'].includes(key))
    ||value.schema!==1||!Array.isArray(value.records)
    ||value.records.length>Object.keys(LIVE_ROOM_CHANNELS).length)return null;
  try{if(bytes(value)>ROOM_MAX_SNAPSHOT_BYTES)return null;}catch{return null;}
  const seen=new Set(),records=[];
  for(const raw of value.records){
    const record=roomRecord(raw,now);
    if(!record||seen.has(record.channel))return null;
    seen.add(record.channel);records.push(record);
  }
  return {schema:1,records};
}

// Derived freshness is not transmitted as if observed at the source. Never
// leave old progress/colour/temperature visible as current after disconnection.
export function effectiveRoomRecord(record,now=Date.now()){
  const validated=roomRecord(record,now);
  if(!validated)return null;
  if(validated.expires_at>now)return {...validated,fresh:true};
  const {progress,...stale}=validated;
  return {...stale,value:'unknown',fresh:false};
}

// Equal timestamps are only idempotent when the entire record is equal.
export function acceptRoomRecord(previous,next,now=Date.now()){
  const record=roomRecord(next,now);
  if(!record)return null;
  if(previous){
    const prior=roomRecord(previous,now);
    if(!prior||prior.channel!==record.channel)return null;
    if(record.observed_at<prior.observed_at)return null;
    if(record.observed_at===prior.observed_at){
      const keys=[...allowedFields];
      if(keys.some(key=>prior[key]!==record[key]))return null;
    }
  }
  return record;
}
