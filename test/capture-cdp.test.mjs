// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar
import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';
import assert from 'node:assert/strict';
import test from 'node:test';
import { connectCapturePipe } from '../scripts/capture-cdp.mjs';

function fixture() {
  const child = new EventEmitter();
  child.stdio = [null, null, null, new PassThrough(), new PassThrough()];
  child.kill=signal=>{child.killedWith=signal;};
  return { child, send: connectCapturePipe(child) };
}
test('capture pipe matches framed replies and ignores unrelated events', async () => {
  const { child, send } = fixture();
  let request;
  child.stdio[3].once('data', data => { request=JSON.parse(data.toString().slice(0,-1)); });
  const result = send('Runtime.evaluate', {expression:'true'}, 'capture-session');
  assert.equal(request.sessionId, 'capture-session');
  child.stdio[4].write('{"method":"Page.loadEventFired"}\0{"id":');
  child.stdio[4].write(`${request.id},"result":{"ready":true}}\0`);
  assert.deepEqual(await result, {ready:true});
});
test('capture pipe reports protocol failure and a dead child without hanging', async () => {
  const { child, send } = fixture();
  const failed = send('Page.navigate');
  child.stdio[4].write('{"id":1,"error":{"message":"navigation rejected"}}\0');
  await assert.rejects(failed, /navigation rejected/);
  const pending = send('Page.captureScreenshot');
  child.emit('exit', 1);
  await assert.rejects(pending, /browser exited/);
  await assert.rejects(send('Browser.close'), /browser exited/);
});

test('capture pipe decodes split UTF8 and multiple framed replies exactly',async()=>{
  const {child,send}=fixture();
  const first=send('Runtime.evaluate'),second=send('Runtime.evaluate');
  const bytes=Buffer.from(JSON.stringify({id:1,result:{text:'snow ☃ and dog 🐶'}})+'\0'+JSON.stringify({id:2,result:{ready:true}})+'\0');
  for(const byte of bytes)child.stdio[4].write(Buffer.from([byte]));
  assert.deepEqual(await first,{text:'snow ☃ and dog 🐶'});assert.deepEqual(await second,{ready:true});
});

test('fragmented production-size frame reply is assembled without losing bytes',async()=>{
  const {child,send}=fixture(),pending=send('Runtime.evaluate');
  const value='x'.repeat(22*1024*1024),bytes=Buffer.from(JSON.stringify({id:1,result:{rgba16:value}})+'\0');
  for(let offset=0;offset<bytes.length;offset+=65536)child.stdio[4].write(bytes.subarray(offset,offset+65536));
  const reply=await pending;assert.ok(reply.rgba16===value,'frame bytes changed during fragmented transfer');
});

test('oversize and invalid replies fail all requests and refuse later work',async()=>{
  for(const payload of [Buffer.alloc(32*1024*1024+1,120),Buffer.from('null\0'),Buffer.from('not-json\0')]){
    const {child,send}=fixture();
    const first=assert.rejects(send('Runtime.evaluate'),/too large|Invalid capture/);
    const second=assert.rejects(send('Runtime.evaluate'),/too large|Invalid capture/);
    child.stdio[4].write(payload);await first;await second;
    await assert.rejects(send('Runtime.evaluate'),/too large|Invalid capture/);
    if(payload.length>32*1024*1024)assert.equal(child.killedWith,'SIGTERM');
  }
});
