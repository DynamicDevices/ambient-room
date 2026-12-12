// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {withOfflineRoomCapture} from '../scripts/offline-room-capture.mjs';

test('candidate capture rejects paths, empty bytes and arbitrary objects before launching a browser',async()=>{
  let invoked=false;
  for(const sceneBundle of ['', '/tmp/candidate.js',Buffer.alloc(0),new Uint8Array([1]),{},null]){
    await assert.rejects(withOfflineRoomCapture(()=>{invoked=true;},{sceneBundle}),/nonempty bytes/);
  }
  assert.equal(invoked,false);
});
