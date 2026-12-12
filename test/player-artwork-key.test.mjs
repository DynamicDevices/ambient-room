// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {playerArtworkKey} from '../scripts/player-artwork-key.mjs';
const snapshot={tracks:[{id:'one',title:'Quiet',durationSeconds:1.5}],index:0,elapsedSeconds:.75,
  status:'playing',playing:true,levels:null,transitionTitle:null};
test('key uses exact samples and visible integer seconds, not sub-second clock noise',()=>{
  assert.equal(playerArtworkKey(snapshot),'[1,[["one","Quiet",72000]],0,0,"playing",null,null]');
  assert.equal(playerArtworkKey({...snapshot,elapsedSeconds:.99}),playerArtworkKey(snapshot));
  assert.notEqual(playerArtworkKey({...snapshot,elapsedSeconds:1}),playerArtworkKey(snapshot));
  assert.notEqual(playerArtworkKey({...snapshot,transitionTitle:'Other'}),playerArtworkKey(snapshot));
});
test('prepared keys refuse measured levels and non-sample-exact durations',()=>{
  assert.throws(()=>playerArtworkKey({...snapshot,levels:[.2]}));
  assert.throws(()=>playerArtworkKey({...snapshot,tracks:[{...snapshot.tracks[0],durationSeconds:1.00001}]}));
});
