// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {makeCheerLightsFeed} from '../cheerlights.mjs';
import {ROOM_MAX_AGE,roomRecord,roomTopic} from '../public/room-contract.js';

// Source-only adapter for an existing authorized application writer. No timer,
// broker connection, credentials or automatic startup is created here. The
// caller must provide an approved writer whose promise means broker acceptance.
export function makeCheerLightsPublisher({publish,stopAt,now=Date.now,feed=makeCheerLightsFeed({now})}={}) {
  if(typeof publish!=='function'||typeof feed!=='function'||typeof now!=='function'
    ||typeof stopAt!=='string'||!Number.isFinite(Date.parse(stopAt))
    ||new Date(Date.parse(stopAt)).toISOString()!==stopAt)throw new TypeError('Writer and canonical fixed deadline required');
  const deadline=Date.parse(stopAt);
  let inFlight=null,lastAccepted=null,lastAcceptedAt=-Infinity;
  const time=()=>{
    const value=now();
    if(!Number.isFinite(value))throw new TypeError('Finite clock required');
    return value;
  };
  async function send(){
    if(time()>=deadline)return {published:false,reason:'deadline'};
    const observation=await feed();
    const clock=time();
    if(clock>=deadline)return {published:false,reason:'deadline'};
    if(!observation||observation.schema!==1||observation.status!=='fresh')return {published:false,reason:'not-fresh'};
    const at=typeof observation.observedAt==='string'?Date.parse(observation.observedAt):NaN;
    const record=roomRecord({schema:1,channel:'cheerlights.color',source:'cheerlights',
      value:observation.color,observed_at:observation.observedAt,expires_at:at+ROOM_MAX_AGE},clock);
    if(!record||record.expires_at<=clock) return {published:false,reason:'invalid-or-expired'};
    const payload=JSON.stringify(record);
    // A cached read must not renew timestamps, and a failed send must remain
    // retryable. Duplicate successful observations need no extra publication.
    if(payload===lastAccepted)return {published:false,reason:'already-accepted'};
    if(at<=lastAcceptedAt)return {published:false,reason:'out-of-order'};
    const beforeSend=time();
    if(beforeSend>=deadline)return {published:false,reason:'deadline'};
    if(record.expires_at<=beforeSend)return {published:false,reason:'invalid-or-expired'};
    await publish(roomTopic('cheerlights.color'),payload,{qos:1,retain:true});
    lastAccepted=payload;lastAcceptedAt=at;
    return {published:true};
  }
  return ()=>{
    if(!inFlight)inFlight=send().finally(()=>{inFlight=null;});
    return inFlight;
  };
}
