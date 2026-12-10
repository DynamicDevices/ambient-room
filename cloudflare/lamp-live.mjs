// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {ROOM_MAX_SNAPSHOT_BYTES,roomSnapshot,roomRecord,acceptRoomRecord} from '../public/room-contract.js';
export const PUBLISH_HOST='ambient-feed.dynamicdevices.co.uk';
export const MAX_AGE=90_000;
export const ROOM_CONTENT_TYPE='application/vnd.ambient-room.v1+json';
export function roomObservation(text,now=Date.now()){
  if(typeof text!=='string'||new TextEncoder().encode(text).length>ROOM_MAX_SNAPSHOT_BYTES)return null;
  let value;try{value=roomSnapshot(JSON.parse(text),now);}catch{return null;}
  // Source records must still be fresh at ingestion. Stored records keep their
  // original timestamps; viewers independently expire them without fake events.
  return value&&value.records.length&&value.records.every(record=>record.expires_at>now)?value:null;
}
const tallRecord=value=>roomRecord({schema:1,channel:'lights.tall',value:value.state,source:'ha',
  observed_at:new Date(value.observed_at).toISOString(),expires_at:Date.parse(value.observed_at)+MAX_AGE});
export function lampObservation(text,now=Date.now()){
  if(typeof text!=='string'||new TextEncoder().encode(text).length>1024)return null;
  let value;try{value=JSON.parse(text);}catch{return null;}
  if(!value||Object.keys(value).join(',')!=='schema,state,observed_at'||JSON.stringify(value)!==text
    ||value.schema!==1||!['on','off','unknown','unavailable'].includes(value.state)
    ||typeof value.observed_at!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$/.test(value.observed_at))return null;
  const at=Date.parse(value.observed_at);
  return Number.isFinite(at)&&at<=now+5000&&now-at<=MAX_AGE?value:null;
}
export async function publish(request,env){
  const url=new URL(request.url);
  if(url.pathname!=='/state'||url.search)return new Response('Not found',{status:404});
  if(request.method!=='POST')return new Response('Method not allowed',{status:405});
  if(!/^[a-f0-9]{64}$/.test(env.LAMP_PUBLISH_KEY??''))return new Response('Unavailable',{status:503});
  const room=request.headers.get('Content-Type')===ROOM_CONTENT_TYPE;
  const limit=room?ROOM_MAX_SNAPSHOT_BYTES:1024;
  const stamp=request.headers.get('X-Ambient-Time')??'',signature=request.headers.get('X-Ambient-Signature')??'';
  if(!/^\d{13}$/.test(stamp)||Math.abs(Date.now()-Number(stamp))>30_000||!/^[a-f0-9]{64}$/.test(signature))return new Response('Unauthorised',{status:401});
  // Bound streaming input as well as declared length; chunked bodies are not an escape.
  if(Number(request.headers.get('Content-Length'))>limit)return new Response('Too large',{status:413});
  const reader=request.body?.getReader();if(!reader)return new Response('Invalid state',{status:400});
  const chunks=[];let size=0;
  try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>limit){await reader.cancel();return new Response('Too large',{status:413});}chunks.push(value);}}catch{return new Response('Invalid state',{status:400});}
  const bytes=new Uint8Array(size);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length;}
  let text;try{text=new TextDecoder('utf-8',{fatal:true}).decode(bytes);}catch{return new Response('Invalid state',{status:400});}
  if(Math.abs(Date.now()-Number(stamp))>30_000)return new Response('Unauthorised',{status:401});
  const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(env.LAMP_PUBLISH_KEY),{name:'HMAC',hash:'SHA-256'},false,['verify']);
  const sig=Uint8Array.from(signature.match(/../g),part=>parseInt(part,16));
  if(!await crypto.subtle.verify('HMAC',key,sig,new TextEncoder().encode(stamp+'\n'+text)))return new Response('Unauthorised',{status:401});
  const value=room?roomObservation(text):lampObservation(text);if(!value)return new Response('Invalid state',{status:400});
  return env.TALL_LAMP.get(env.TALL_LAMP.idFromName('tall-lamp')).fetch('https://lamp/'+(room?'room-publish':'publish'),{method:'POST',body:JSON.stringify(value)});
}

export class TallLamp{
  constructor(ctx){
    this.ctx=ctx;this.latest=null;this.roomLatest=new Map();this.timers=new Map();this.sockets=new Set();
    ctx.blockConcurrencyWhile(async()=>{
      this.latest=await ctx.storage.get('latest')??null;
      const stored=roomSnapshot(await ctx.storage.get('room-latest'));
      if(stored)this.roomLatest=new Map(stored.records.map(record=>[record.channel,record]));
      if(this.latest){const record=tallRecord(this.latest);if(record&&!this.roomLatest.has(record.channel))this.roomLatest.set(record.channel,record);}
    });
  }
  expireSocket(socket){
    // Alarms may run late: enforce the authenticated socket's deadline directly,
    // with an alarm as a wake/recovery backstop. Never send state after expiry.
    const remaining=this.timers.get(socket)?.expires-Date.now();
    if(remaining<=0){try{socket.close(4001,'Session expired');}catch{}return;}
    const entry=this.timers.get(socket);clearTimeout(entry?.timer);
    entry.timer=setTimeout(()=>{try{socket.close(4001,'Session expired');}catch{}},Math.min(remaining,86400000));
  }
  snapshot(room=false){
    if(room)return {schema:1,records:[...this.roomLatest.values()]};
    const fresh=this.latest&&Date.now()-Date.parse(this.latest.observed_at)<MAX_AGE;
    return {schema:1,state:fresh?this.latest.state:'unknown',observed_at:this.latest?.observed_at??null,
      expires_at:fresh?Date.parse(this.latest.observed_at)+MAX_AGE:0};
  }
  async schedule(){
    const times=[...this.timers.values()].map(entry=>entry.expires).filter(at=>at>Date.now());
    if(this.latest&&Date.parse(this.latest.observed_at)+MAX_AGE>Date.now())times.push(Date.parse(this.latest.observed_at)+MAX_AGE);
    for(const record of this.roomLatest.values())if(record.expires_at>Date.now())times.push(record.expires_at);
    if(times.length)await this.ctx.storage.setAlarm(Math.max(Date.now()+1,Math.min(...times)));
  }
  fanout(){
    for(const socket of this.sockets){
      try{const entry=this.timers.get(socket);if(entry.expires<=Date.now())socket.close(4001,'Session expired');else socket.send(JSON.stringify(this.snapshot(entry.room)));}catch{try{socket.close(4011,'Reconnect');}catch{}}
    }
  }
  async fetch(request){
    const url=new URL(request.url);
    if(url.pathname==='/room-publish'&&request.method==='POST'){
      const next=roomObservation(await request.text());if(!next)return new Response('Invalid state',{status:400});
      // Check the whole batch before committing any member. A conflict in one
      // channel cannot partially apply the other channels in that snapshot.
      for(const record of next.records){
        if(!acceptRoomRecord(this.roomLatest.get(record.channel),record))return new Response('Replay',{status:409});
        if(record.channel==='lights.tall'&&this.latest){
          const at=Date.parse(record.observed_at),before=Date.parse(this.latest.observed_at);
          if(at<before||at===before&&record.value!==this.latest.state)return new Response('Replay',{status:409});
        }
      }
      const merged=new Map(this.roomLatest);
      for(const record of next.records)merged.set(record.channel,record);
      const tall=next.records.find(record=>record.channel==='lights.tall');
      const update={'room-latest':{schema:1,records:[...merged.values()]}};
      if(tall)update.latest={schema:1,state:tall.value,observed_at:tall.observed_at};
      await this.ctx.storage.put(update);
      this.roomLatest=merged;if(tall)this.latest=update.latest;
      this.fanout();await this.schedule();return new Response(null,{status:204});
    }
    if(url.pathname==='/publish'&&request.method==='POST'){
      const next=lampObservation(await request.text());if(!next)return new Response('Invalid state',{status:400});
      if(this.latest){
        const order=Date.parse(next.observed_at)-Date.parse(this.latest.observed_at);
        if(order<0||order===0&&JSON.stringify(next)!==JSON.stringify(this.latest))return new Response('Replay',{status:409});
        if(order===0)return new Response(null,{status:204});
      }
      const record=tallRecord(next);
      if(!record||!acceptRoomRecord(this.roomLatest.get('lights.tall'),record))return new Response('Replay',{status:409});
      this.latest=next;this.roomLatest.set('lights.tall',record);
      await this.ctx.storage.put({latest:next,'room-latest':this.snapshot(true)});this.fanout();await this.schedule();
      return new Response(null,{status:204});
    }
    if(!['/view','/room-view'].includes(url.pathname)||request.method!=='GET'||request.headers.get('Upgrade')?.toLowerCase()!=='websocket')return new Response('Not found',{status:404});
    const expires=Number(request.headers.get('X-Session-Expires'));
    if(!Number.isFinite(expires)||expires<=Date.now())return new Response('Session expired',{status:401});
    if(this.sockets.size>=32)return new Response('Try later',{status:503});
    const pair=new WebSocketPair(),client=pair[0],server=pair[1];
    const room=url.pathname==='/room-view';
    server.accept();this.sockets.add(server);this.timers.set(server,{expires,room});this.expireSocket(server);
    server.addEventListener('message',()=>this.webSocketMessage(server));
    server.addEventListener('close',()=>this.webSocketClose(server));server.addEventListener('error',()=>this.webSocketError(server));
    server.send(JSON.stringify(this.snapshot(room)));await this.schedule();
    return new Response(null,{status:101,webSocket:client,headers:{'Cache-Control':'private, no-store'}});
  }
  webSocketMessage(socket){socket.close(4003,'Read only');}
  async webSocketClose(socket){clearTimeout(this.timers.get(socket)?.timer);this.timers.delete(socket);this.sockets.delete(socket);try{socket.close(1000);}catch{}await this.schedule();}
  async webSocketError(socket){clearTimeout(this.timers.get(socket)?.timer);this.timers.delete(socket);this.sockets.delete(socket);try{socket.close(4011,'Reconnect');}catch{}await this.schedule();}
  async alarm(){this.fanout();await this.schedule();}
}
