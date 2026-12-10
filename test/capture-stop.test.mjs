// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {captureStopControl} from '../scripts/capture-stop.mjs';
import {withOfflineRoomCapture} from '../scripts/offline-room-capture.mjs';

test('capture stop retains the first signal and does not remove unrelated listeners',()=>{
  const source=new EventEmitter(),unrelated=()=>{};source.on('SIGTERM',unrelated);
  const stop=captureStopControl(source);
  assert.equal(stop.signal.aborted,false);
  source.emit('SIGTERM');assert.equal(stop.signal.aborted,true);assert.equal(stop.reason,'SIGTERM');
  source.emit('SIGINT');assert.equal(stop.reason,'SIGTERM');
  stop.dispose();stop.dispose();
  assert.deepEqual(source.listeners('SIGTERM'),[unrelated]);assert.equal(source.listenerCount('SIGINT'),0);
});

test('disposing capture stop does not fabricate a cancellation',()=>{
  const source=new EventEmitter(),stop=captureStopControl(source);stop.dispose();
  source.emit('SIGINT');assert.equal(stop.signal.aborted,false);assert.equal(stop.reason,null);
});

test('already-cancelled export refuses work before launching a browser',async()=>{
  const controller=new AbortController();controller.abort();let entered=false;
  await assert.rejects(withOfflineRoomCapture(async()=>{entered=true;},{signal:controller.signal}),{name:'AbortError'});
  assert.equal(entered,false);
});
