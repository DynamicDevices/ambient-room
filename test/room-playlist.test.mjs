// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readPcmWave,assemblePlaylist} from '../scripts/room-playlist.mjs';
import {playerSnapshot} from '../public/room-player-display.js';
function wave(samples){
  const bytes=Buffer.alloc(44+samples.length*2);bytes.write('RIFF');bytes.writeUInt32LE(bytes.length-8,4);bytes.write('WAVEfmt ',8);
  bytes.writeUInt32LE(16,16);bytes.writeUInt16LE(1,20);bytes.writeUInt16LE(1,22);bytes.writeUInt32LE(48000,24);
  bytes.writeUInt32LE(96000,28);bytes.writeUInt16LE(2,32);bytes.writeUInt16LE(16,34);bytes.write('data',36);bytes.writeUInt32LE(samples.length*2,40);
  samples.forEach((value,i)=>bytes.writeInt16LE(value,44+i*2));return bytes;
}
const track=(id,samples)=>({id,title:`Tune ${id}`,wav:wave(samples)});
test('prepared playlist preserves every PCM sample and records exact frame boundaries',()=>{
  const tracks=[track('a',[0,200,-200,0]),track('b',[0,80,0])],result=assemblePlaylist(tracks);
  assert.deepEqual(readPcmWave(result.wav),Buffer.concat(tracks.map(track=>readPcmWave(track.wav))));
  assert.equal(result.manifest.frames,7);assert.equal(result.manifest.tracks[1].startFrame,4);
  assert.equal(result.manifest.tracks[1].durationSeconds,3/48000);
  assert.equal(result.manifest.samplePeak,200/32768);assert.equal(result.manifest.clippedSamples,0);
  assert.ok(result.manifest.joins.every(join=>join.step===0));
});
test('actual prepared timeline selects the right tune and wraps at its exact sample boundary',()=>{
  const {manifest}=assemblePlaylist([track('a',[0,1,0]),track('b',[0,2,0])]);
  const value=positionSeconds=>playerSnapshot({playlist:manifest.tracks,positionSeconds,playing:true});
  assert.equal(value(2/48000).tracks[value(2/48000).index].id,'a');
  assert.equal(value(3/48000).tracks[value(3/48000).index].id,'b');
  assert.equal(value(6/48000).index,0);
});
test('sample peaks and loop seam steps are measured, not described as musical acceptance',()=>{
  const {manifest}=assemblePlaylist([track('a',[-32768,32767])]);
  assert.equal(manifest.clippedSamples,2);assert.equal(manifest.joins[0].step,65535);assert.equal(manifest.liveDeployment,false);
});
test('malformed RIFF, unsupported format, empty PCM and duplicate identity fail closed',()=>{
  for(const modify of [bytes=>bytes.writeUInt32LE(999,4),bytes=>bytes.writeUInt32LE(999,40),
    bytes=>bytes.writeUInt16LE(2,22),bytes=>bytes.writeUInt32LE(44100,24),bytes=>bytes.writeUInt16LE(3,20)]){
    const bytes=wave([0,1,0]);modify(bytes);assert.throws(()=>readPcmWave(bytes));
  }
  assert.throws(()=>readPcmWave(wave([])));assert.throws(()=>assemblePlaylist([]));
  assert.throws(()=>assemblePlaylist([track('a',[0]),track('a',[0])]));
});
