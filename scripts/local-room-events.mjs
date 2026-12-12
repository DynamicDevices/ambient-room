// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {roomRecord,acceptRoomRecord,roomSnapshot} from '../public/room-contract.js';

export function localRoomRecord(channel,value,now=Date.now()){
  if(channel==='lights.tall'&&value&&Object.keys(value).sort().join(',')==='observed_at,schema,state'
    &&value.schema===1&&typeof value.observed_at==='string'
    &&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|\+00:00)$/.test(value.observed_at)){
    // Same legacy wire adaptation as the accepted production tall-lamp bridge.
    // Derive expiry from its source time, never from receipt/reconnect time.
    const at=Date.parse(value.observed_at);if(!Number.isFinite(at))return null;
    return roomRecord({schema:1,channel,value:value.state,source:'ha',observed_at:new Date(at).toISOString(),expires_at:at+90000},now);
  }
  return value?.channel===channel?roomRecord(value,now):null;
}

export function admitLocalRoomEvents(req){
  return req.method==='GET'&&req.url==='/api/live/room/events'
    &&req.headers.host==='127.0.0.1:8787'
    &&(!req.headers.origin||req.headers.origin==='http://127.0.0.1:8787')
    &&(!req.headers['sec-fetch-site']||req.headers['sec-fetch-site']==='same-origin');
}

// No MQTT credential or entity identity enters this feed. Caller owns the reader.
export function createLocalRoomFeed({now=Date.now,deadline}={}){
  if(!Number.isFinite(deadline)||deadline<=now())throw new Error('Finite live deadline required');
  const records=new Map(),clients=new Set();let available=false,closed=false;
  function send(response,event,data){
    if(!response.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`)){
      clients.delete(response);response.destroy();return false;
    }
    return true;
  }
  function unavailable(){available=false;for(const response of clients)send(response,'unavailable',{});}
  return {
    update(value){
      if(closed||now()>=deadline)throw new Error('Local feed ended');
      const record=roomRecord(value,now());
      if(!record||record.channel.startsWith('printers.')||!acceptRoomRecord(records.get(record.channel),record,now())){
        unavailable();throw new Error('Invalid or nonmonotonic local room observation');
      }
      records.set(record.channel,record);available=true;
      const snapshot=roomSnapshot({schema:1,records:[...records.values()]},now());
      if(!snapshot)throw new Error('Invalid local room snapshot');
      for(const response of clients)send(response,'message',snapshot);
    },
    connect(req,response){
      if(!admitLocalRoomEvents(req)){response.writeHead(403);response.end();return;}
      if(closed||now()>=deadline||!available){response.writeHead(503);response.end();return;}
      if(clients.size>=2){response.writeHead(429);response.end();return;}
      response.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-store',
        'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'"});
      clients.add(response);response.on('close',()=>clients.delete(response));
      send(response,'message',{schema:1,records:[...records.values()]});
    },
    disconnect:unavailable,
    close(){closed=true;unavailable();for(const response of clients)response.end();clients.clear();},
    get summary(){return {available,channels:[...records.keys()],clients:clients.size,closed};}
  };
}
