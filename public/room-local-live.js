// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {LIVE_ROOM_CHANNELS,ROOM_MAX_SNAPSHOT_BYTES,roomSnapshot,effectiveRoomRecord,acceptRoomRecord,roomSource} from './room-contract.js';

// Separate opt-in developer transport. Production WSS never falls back to HTTP.
export function followLocalRoom(apply,{Source=EventSource,location=globalThis.location,now=Date.now,
  timers={set:(fn,delay)=>setTimeout(fn,delay),clear:id=>clearTimeout(id)}}={}){
  if(location.protocol!=='http:'||location.hostname!=='127.0.0.1'||location.port!=='8787')throw new Error('Exact loopback preview required');
  let stopped=false,connected=false,expiry,current=new Map();const watermarks=new Map();
  function emit(){
    timers.clear(expiry);if(stopped)return;
    const at=now(),channels={},deadlines=[];
    for(const channel of Object.keys(LIVE_ROOM_CHANNELS)){
      const record=connected?effectiveRoomRecord(current.get(channel),at):null;
      channels[channel]=record??{channel,value:'unknown',source:roomSource(channel),fresh:false};
      if(record?.fresh)deadlines.push(record.expires_at);
    }
    apply({schema:1,connected,channels});
    if(deadlines.length)expiry=timers.set(emit,Math.max(1,Math.min(...deadlines)-at));
  }
  const source=new Source('http://127.0.0.1:8787/api/live/room/events');
  const unavailable=()=>{if(!stopped){connected=false;emit();}};
  const stop=()=>{if(stopped)return;stopped=true;timers.clear(expiry);source.onmessage=source.onerror=null;source.removeEventListener('unavailable',unavailable);source.close();};
  source.addEventListener('unavailable',unavailable);
  source.onmessage=event=>{
    if(stopped)return;
    let value;
    try{if(typeof event.data==='string'&&new TextEncoder().encode(event.data).length<=ROOM_MAX_SNAPSHOT_BYTES)value=roomSnapshot(JSON.parse(event.data),now());}catch{}
    if(!value||value.records.some(record=>!acceptRoomRecord(watermarks.get(record.channel),record,now()))){
      unavailable();stop();return;
    }
    current=new Map(value.records.map(record=>[record.channel,record]));
    for(const record of value.records)watermarks.set(record.channel,record);
    connected=true;emit();
  };
  source.onerror=unavailable;emit();
  return stop;
}
