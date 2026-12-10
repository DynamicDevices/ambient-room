// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {LIVE_ROOM_CHANNELS,ROOM_MAX_SNAPSHOT_BYTES,roomSnapshot,effectiveRoomRecord,acceptRoomRecord,roomSource} from './room-contract.js';
export function liveValue(value,now=Date.now()){
  if(!value||value.schema!==1||!['on','off','unknown','unavailable'].includes(value.state)
    ||!(value.observed_at===null||typeof value.observed_at==='string')||!Number.isFinite(value.expires_at))return null;
  if(value.expires_at!==0&&(!Number.isFinite(Date.parse(value.observed_at))
    ||value.expires_at!==Date.parse(value.observed_at)+90000||value.expires_at>now+95000))return null;
  return {...value,state:value.expires_at>now?value.state:'unknown'};
}
// Transport owns no room controls or credentials. Capture/local previews never call it.
export function followTallLamp(apply,{Socket=WebSocket,location=globalThis.location}={}){
  let socket,retry,expiry,stopped=false,delay=1000;
  const unknown=()=>apply({schema:1,state:'unknown',observed_at:null,expires_at:0,received_at:Date.now()});
  function connect(){
    if(stopped)return;
    socket=new Socket('wss://'+location.host+'/api/live/tall');
    socket.onmessage=event=>{
      if(typeof event.data!=='string'||event.data.length>1024){socket.close();return;}
      let value;try{value=liveValue(JSON.parse(event.data));}catch{}
      if(!value){socket.close();return;}
      delay=1000;clearTimeout(expiry);apply({...value,received_at:Date.now()});
      if(value.expires_at>Date.now())expiry=setTimeout(unknown,value.expires_at-Date.now());
    };
    socket.onerror=()=>socket.close();
    socket.onclose=()=>{clearTimeout(expiry);unknown();if(!stopped){retry=setTimeout(connect,delay);delay=Math.min(30000,delay*2);}};
  }
  unknown();connect();
  return ()=>{stopped=true;clearTimeout(retry);clearTimeout(expiry);socket?.close();};
}

// Whole-room transport is observation-only. The callback receives explicit
// unknowns for missing, expired or disconnected channels, never preview defaults.
export function followRoom(apply,{Socket=WebSocket,location=globalThis.location,now=Date.now,
  timers={set:(callback,delay)=>setTimeout(callback,delay),clear:handle=>clearTimeout(handle)}}={}){
  let socket,retry,expiry,stopped=false,delay=1000,connected=false;
  let current=new Map();const watermarks=new Map();
  function emit(){
    if(stopped)return;
    timers.clear(expiry);
    const at=now(),channels={},deadlines=[];
    for(const channel of Object.keys(LIVE_ROOM_CHANNELS)){
      const record=connected?effectiveRoomRecord(current.get(channel),at):null;
      channels[channel]=record??{channel,value:'unknown',source:roomSource(channel),fresh:false};
      if(record?.fresh)deadlines.push(record.expires_at);
    }
    apply({schema:1,connected,channels});
    if(deadlines.length)expiry=timers.set(emit,Math.max(1,Math.min(...deadlines)-at));
  }
  function connect(){
    if(stopped)return;
    const active=new Socket('wss://'+location.host+'/api/live/room');socket=active;
    active.onmessage=event=>{
      if(stopped||socket!==active)return;
      let value;
      try{
        if(typeof event.data==='string'&&new TextEncoder().encode(event.data).length<=ROOM_MAX_SNAPSHOT_BYTES)
          value=roomSnapshot(JSON.parse(event.data),now());
      }catch{}
      if(!value||value.records.some(record=>!acceptRoomRecord(watermarks.get(record.channel),record,now()))){connected=false;emit();active.close();return;}
      current=new Map(value.records.map(record=>[record.channel,record]));
      for(const record of value.records)watermarks.set(record.channel,record);
      connected=true;delay=1000;emit();
    };
    active.onerror=()=>{if(!stopped&&socket===active){connected=false;emit();}active.close();};
    active.onclose=()=>{
      if(stopped||socket!==active)return;
      connected=false;emit();retry=timers.set(connect,delay);delay=Math.min(30000,delay*2);
    };
  }
  emit();connect();
  return ()=>{stopped=true;timers.clear(retry);timers.clear(expiry);socket?.close();};
}
