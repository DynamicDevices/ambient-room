// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {build} from 'esbuild';
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {createHmac} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import WebSocket from 'ws';
test('real Worker runtime upgrades, fans out, expires sockets and denies control messages',{timeout:15000},async()=>{
  const {outputFiles}=await build({stdin:{contents:`
    import {TallLamp,publish} from './cloudflare/lamp-live.mjs';
    export {TallLamp};
    export default {fetch(request,env){
      if(new URL(request.url).pathname==='/state')return publish(request,env);
      const view=new URL(request.url).pathname==='/room-view'?'room-view':'view';
      return env.TALL_LAMP.get(env.TALL_LAMP.idFromName('tall-lamp')).fetch('https://lamp/'+view,{
        headers:{Upgrade:'websocket','X-Session-Expires':request.headers.get('X-Test-Expires')}});
    }};`,resolveDir:fileURLToPath(new URL('../',import.meta.url))},bundle:true,format:'esm',write:false});
  const key='b'.repeat(64),mf=new Miniflare(convertV4MiniflareOptions({workers:[{name:'lamp-test',modules:true,script:outputFiles[0].text,compatibilityDate:'2026-12-09',
    durableObjects:{TALL_LAMP:{className:'TallLamp',useSQLite:true}},bindings:{LAMP_PUBLISH_KEY:key}}],port:0}));
  const sockets=[];
  try{
    const url=new URL('/view',await mf.ready);url.protocol='ws:';
    const socket=new WebSocket(url,{headers:{'X-Test-Expires':String(Date.now()+3000)}});sockets.push(socket);
    const nextMessage=(target=socket)=>new Promise((resolve,reject)=>{const timeout=setTimeout(()=>reject(new Error('Missing socket state')),2500);target.once('message',data=>{clearTimeout(timeout);resolve(JSON.parse(data));});});
    assert.equal((await nextMessage()).state,'unknown');
    const message=nextMessage(),value={schema:1,state:'on',observed_at:new Date().toISOString()},body=JSON.stringify(value),stamp=String(Date.now());
    const result=await mf.dispatchFetch('https://test/state',{method:'POST',body,headers:{'X-Ambient-Time':stamp,'X-Ambient-Signature':createHmac('sha256',key).update(stamp+'\n'+body).digest('hex')}});
    assert.equal(result.status,204);assert.equal((await message).state,'on');
    const roomUrl=new URL(url);roomUrl.pathname='/room-view';
    const room=new WebSocket(roomUrl,{headers:{'X-Test-Expires':String(Date.now()+3000)}});sockets.push(room);
    assert.equal((await nextMessage(room)).records[0].channel,'lights.tall');
    const roomMessage=nextMessage(room),roomTime=Date.now();
    const roomBody=JSON.stringify({schema:1,records:[{schema:1,channel:'monitors.working',value:'code',source:'manual-helper',
      observed_at:new Date(roomTime).toISOString(),expires_at:roomTime+90000}]});
    const roomStamp=String(Date.now());
    assert.equal((await mf.dispatchFetch('https://test/state',{method:'POST',body:roomBody,headers:{
      'Content-Type':'application/vnd.ambient-room.v1+json','X-Ambient-Time':roomStamp,
      'X-Ambient-Signature':createHmac('sha256',key).update(roomStamp+'\n'+roomBody).digest('hex')}})).status,204);
    const snapshot=await roomMessage;
    assert.equal(snapshot.records.find(x=>x.channel==='monitors.working').value,'code');
    assert.equal(snapshot.records.find(x=>x.channel==='lights.tall').value,'on');
    assert.ok(snapshot.records.every(x=>!Object.hasOwn(x,'entity_id')));
    const roomDenied=new Promise(resolve=>room.once('close',resolve));
    room.send('turn on');assert.equal(await roomDenied,4003);
    const closed=new Promise((resolve,reject)=>{const timeout=setTimeout(()=>reject(new Error('Socket did not expire')),5000);socket.once('close',code=>{clearTimeout(timeout);resolve(code);});});
    assert.equal(await closed,4001);
    const control=new WebSocket(url,{headers:{'X-Test-Expires':String(Date.now()+10000)}});sockets.push(control);
    await new Promise(resolve=>control.once('open',resolve));
    const denied=new Promise(resolve=>control.once('close',resolve));
    control.send('turn on');assert.equal(await denied,4003);
  }finally{for(const socket of sockets)try{socket.close();}catch{}await mf.dispose();}
});
