// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import test from 'node:test';
import {SIGNED_NATIVE10_PROFILE,requireSignedNative10Profile} from './native10-live-profile.mjs';
import {observedEncoder} from '../../scripts/browser-observed-encoder.mjs';

test('complete signed native10 profile maps to the native runtime only',()=>{
 const {mode,profile}=requireSignedNative10Profile({...SIGNED_NATIVE10_PROFILE});
 assert.equal(mode,'native-ten-minute-10fps');
 assert.deepEqual(profile,SIGNED_NATIVE10_PROFILE);
 assert.equal(profile.long_mode_frames,profile.fps*profile.long_mode_media_seconds);
 assert.equal(profile.packet_time_base,'1/'+profile.fps);
});

test('native10 preparation refuses partial, extra and mismatched signed fields',()=>{
 for(const candidate of [undefined,null,{}, {fps:10},{...SIGNED_NATIVE10_PROFILE,mode:'native-ten-minute-10fps'}])
  assert.throws(()=>requireSignedNative10Profile(candidate),/Complete exact signed/);
 for(const [key,value] of Object.entries(SIGNED_NATIVE10_PROFILE)){
  const missing={...SIGNED_NATIVE10_PROFILE};delete missing[key];
  assert.throws(()=>requireSignedNative10Profile(missing),/Complete exact signed/,key);
  const changed=typeof value==='number'?value+1:typeof value==='boolean'?!value:value+' changed';
  assert.throws(()=>requireSignedNative10Profile({...SIGNED_NATIVE10_PROFILE,[key]:changed}),/Complete exact signed/,key);
 }
});

test('browser encoder rejects native10 before invoking any browser evaluator',async()=>{
 let evaluated=false;
 await assert.rejects(observedEncoder({mode:'native-ten-minute-10fps',evaluate:()=>{evaluated=true;}}),/native10 requires the native encoder/);
 assert.equal(evaluated,false);
});
