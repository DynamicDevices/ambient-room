// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {VideoAdmission,qualificationLimits,MAX_ENCODED_BYTES} from '../scripts/browser-room-transport.mjs';
import {LIVE_ROOM_CHANNELS,roomSource} from '../public/room-contract.js';
const source='a'.repeat(64),at=1700000000000,sha=b=>createHash('sha256').update(b).digest('hex');
function observation(now){return Buffer.from(JSON.stringify({schema:1,records:Object.keys(LIVE_ROOM_CHANNELS).map(channel=>({schema:1,channel,value:'unknown',source:roomSource(channel),observed_at:new Date(now).toISOString(),expires_at:now+90000}))}));}
function frame(sequence,bytes,payload){return {header:{schema:1,kind:'video',sequence,pts_us:sequence*50000,duration_us:50000,keyframe:sequence===0,source_sha256:source,observation_sha256:sha(bytes),payload_sha256:sha(payload)},payload};}
test('only two immutable finite profiles; default and message limits unchanged',()=>{
 assert.deepEqual(qualificationLimits(),{mode:'diagnostic',frames:320,videoBytes:16777216,activeMs:16000,browserMs:180000,guestSeconds:180});
 assert.deepEqual(qualificationLimits('ten-minute-qualification'),{mode:'ten-minute-qualification',frames:12000,videoBytes:450000000,activeMs:602000,browserMs:780000,guestSeconds:900});
 assert.equal(MAX_ENCODED_BYTES,16777216);assert(Object.isFrozen(qualificationLimits()));
 for(const mode of [null,{},'production','ten-minute','',12000])assert.throws(()=>qualificationLimits(mode));
});
test('controlled full12000-frame admission preserves timestamps and refuses frame12001',()=>{
 const receiver=new VideoAdmission(source,0,{mode:'ten-minute-qualification'}),payload=Buffer.from('x');
 for(let i=0;i<12000;i++){
  const now=at+i*50,bytes=observation(now);
  receiver.accept(frame(i,bytes,payload),bytes,{earliest:now,latest:now+1},{renderStartedMonoMs:i*50,admittedMonoMs:i*50+(i===11999?2000:1)});
 }
 assert.deepEqual(receiver.finish(12000),{frames:12000,bytes:12000});
 const short=new VideoAdmission(source,0),bytes=observation(at);
 for(let i=0;i<320;i++)short.accept(frame(i,bytes,payload),bytes,{earliest:at,latest:at+1},{renderStartedMonoMs:i*50,admittedMonoMs:i*50+1});
 assert.throws(()=>short.accept(frame(320,bytes,payload),bytes,{earliest:at,latest:at+1},{renderStartedMonoMs:16000,admittedMonoMs:16001}),/excessive/);
});
test('450MB is cumulative only;16MiB per message and602s active guard remain enforced',()=>{
 const bytes=observation(at),payload=Buffer.alloc(MAX_ENCODED_BYTES),receiver=new VideoAdmission(source,0,{mode:'ten-minute-qualification'});
 for(let i=0;i<26;i++)receiver.accept(frame(i,bytes,payload),bytes,{earliest:at,latest:at+1},{renderStartedMonoMs:i*50,admittedMonoMs:i*50+1});
 assert.throws(()=>receiver.accept(frame(26,bytes,payload),bytes,{earliest:at,latest:at+1},{renderStartedMonoMs:1300,admittedMonoMs:1301}),/overflow/);
 const timed=new VideoAdmission(source,0,{mode:'ten-minute-qualification'}),tiny=Buffer.from('x');
 assert.throws(()=>timed.accept(frame(0,bytes,tiny),bytes,{earliest:at,latest:at+1},{renderStartedMonoMs:602001,admittedMonoMs:602001}),/deadline/);
});
