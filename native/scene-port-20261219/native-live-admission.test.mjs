// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// SYNTHETIC unit inputs only; no source, GPU or actual-media acceptance claim.
import assert from 'node:assert/strict';
import test from 'node:test';
import {NativeLiveAdmission} from './native-live-admission.mjs';
import {sharedWorkerFrameLimit} from './guarded-unit.mjs';
import {Native20PacketInbox,Native10PacketInbox} from './native-20fps-packets.mjs';
import {adler0} from './native-packet-inbox-10fps-20261218.mjs';
import {roomSource} from '../../public/room-contract.js';
import {remoteNowBounds,NATIVE10_MODE,frameDurationUs,qualificationLimits} from '../../scripts/browser-room-transport.mjs';
const BASE=Date.parse('2026-12-19T20:00:00Z'),binding='a'.repeat(64);
function snapshot(at=BASE,changes={},omit=[]){
 const values={'lights.tall':'on','lights.small':'on','lights.soldering':'off','lights.ceiling':'on','monitors.working':'off','monitors.soldering':'off','outside.time':'day','outside.weather':'clear','printers.a1':'idle','printers.h2c':'idle','panda.presence':'absent','riley.presence':'absent','christmas.mode':'off','wardrobe.door':'closed','scalextric.mode':'off','heating.demand':'off','heating.temperature':19.5,...changes};
 return Buffer.from(JSON.stringify({schema:1,records:Object.entries(values).filter(([channel])=>!omit.includes(channel)).map(([channel,value])=>({schema:1,channel,value,source:roomSource(channel),observed_at:new Date(at).toISOString(),expires_at:at+90000,...(channel==='heating.temperature'?{unit:'C'}:{})}))}));
}
const wire=(snapshot,seconds)=>{const b=Buffer.alloc(32);b.writeUInt32LE(28);b.write('ARF2',4);b.writeUInt32LE(Math.round(seconds*20),8);b.writeDoubleLE(seconds,12);return b;};
function fixture(mode='ten-minute-qualification'){const time={wall:BASE,mono:1000},clock={lowerMs:-1,upperMs:1,anchorWallMs:BASE,anchorMonoMs:1000};let clocks=0;
 const a=new NativeLiveAdmission({mode,rendererBindingSha256:binding,originMonoMs:1000,monoNow:()=>time.mono,wallNow:()=>time.wall,clockNow:()=>{clocks++;return remoteNowBounds(clock,{wallMs:time.wall,monoMs:time.mono});}});
 const tick=sequence=>{time.wall=BASE+sequence*frameDurationUs(mode)/1000;time.mono=1000+sequence*frameDurationUs(mode)/1000;};
 const encode=(sequence,draw)=>a.encoded({sequence,payload:Buffer.from([0,0,1,0x65]),keyframe:sequence===0,stateWireSha256:draw.state_wire_sha256});
 return {a,time,tick,encode,get clocks(){return clocks;}};
}
test('all12000 exact20fps frames use original admission and target ACKs',()=>{
 const f=fixture();
 for(let i=0;i<12000;i++){f.tick(i);const staged=f.a.stage(snapshot(f.time.wall));assert.equal(staged.sequence,i);const d=f.a.beforeDraw(i,wire),o=f.encode(i,d);assert.equal(o.header.pts_us,i*50000);assert.equal(o.header.source_sha256,binding);f.a.targetAck({sequence:i,pts_us:i*50000,lag_ms:1});}
 const result=f.a.finish(12000);assert.equal(result.frames,12000);assert.equal(f.clocks,12000*4,'One clock interval per staging/pre-draw/post-translation/post-output validation, not per row');
 assert.throws(()=>f.a.stage(snapshot()),/failed\/ended/);
});
test('native10 admits6000 distinct100ms frames with unchanged source/clock/ACK gates',()=>{
 const f=fixture(NATIVE10_MODE),limits=qualificationLimits(NATIVE10_MODE);
 assert.equal(limits.frames,6000);assert.equal(limits.activeMs,602000);
 assert.equal(frameDurationUs(),50000);assert.equal(qualificationLimits('ten-minute-qualification').frames,12000);
 const wire10=(snapshot,seconds)=>{const b=wire(snapshot,seconds);b.writeUInt32LE(Math.round(seconds*10),8);return b;};
 for(let i=0;i<6000;i++){
  f.tick(i);assert.equal(f.a.stage(snapshot(f.time.wall)).seconds,i/10);
  const d=f.a.beforeDraw(i,wire10),o=f.encode(i,d);
  assert.equal(o.header.pts_us,i*100000);assert.equal(o.header.duration_us,100000);
  f.a.targetAck({sequence:i,pts_us:i*100000,lag_ms:1});
 }
 assert.equal(f.a.finish(6000).frames,6000);assert.equal(f.clocks,6000*4);
});
test('the actual shared-worker gate admits native10 and rejects unknown modes',()=>{
 assert.equal(sharedWorkerFrameLimit(NATIVE10_MODE),6000);
 assert.equal(sharedWorkerFrameLimit('ten-minute-qualification'),12000);
 assert.equal(sharedWorkerFrameLimit('diagnostic'),320);
 for(const mode of [undefined,null,'native10','unbounded',6000])assert.throws(()=>sharedWorkerFrameLimit(mode));
});
test('ten-fps packet decoder refuses20fps metadata rather than retiming it',()=>{
 const inbox=new Native10PacketInbox({onPacket:()=>assert.fail('wrong cadence emitted')});
 assert.throws(()=>inbox.metadata(Buffer.from('#tb 0: 1/20\n')),/timestamp base/);
});
test('native10 preserves the original two-second draw lag refusal',()=>{
 const f=fixture(NATIVE10_MODE);f.a.stage(snapshot());f.time.mono+=2001;f.time.wall+=2001;
 assert.throws(()=>f.a.beforeDraw(0,wire),/Late or discontinuous/);
});
test('four TOTAL includes frames encoded but not yet acknowledged',()=>{
 const f=fixture();for(let i=0;i<4;i++){f.tick(i);f.a.stage(snapshot(f.time.wall));const d=f.a.beforeDraw(i,wire);f.encode(i,d);}
 assert.throws(()=>f.a.stage(snapshot(f.time.wall)),/Four TOTAL/);
 assert.throws(()=>f.a.targetAck({sequence:0,pts_us:0,lag_ms:1}),/failed\/ended/);
});
test('future staged observations do not invalidate earlier in-flight frames',()=>{
 const f=fixture();f.a.stage(snapshot(BASE));f.tick(1);f.a.stage(snapshot(BASE+50,{'lights.tall':'off'}));f.tick(0);
 const d=f.a.beforeDraw(0,wire);f.encode(0,d);f.a.targetAck({sequence:0,pts_us:0,lag_ms:0});
 f.tick(1);f.encode(1,f.a.beforeDraw(1,wire));f.a.targetAck({sequence:1,pts_us:50000,lag_ms:0});
});
test('caller mutation cannot change retained observations or encoded output',()=>{
 const f=fixture(),bytes=snapshot();f.a.stage(bytes);bytes.fill(0);const d=f.a.beforeDraw(0,wire),payload=Buffer.from([0,0,1,0x65]);
 const output=f.a.encoded({sequence:0,payload,keyframe:true,stateWireSha256:d.state_wire_sha256});payload.fill(0);assert.equal(output.payload[3],0x65);assert.equal(JSON.parse(output.observationBytes).records.length,17);
});
test('expired source at staging is refused and poisons the session',()=>{const f=fixture();assert.throws(()=>f.a.stage(snapshot(BASE-100000)));assert.throws(()=>f.a.stage(snapshot()),/failed\/ended/);});
test('missing required channel is refused; absent optional colour was accepted',()=>{const f=fixture();assert.throws(()=>f.a.stage(snapshot(BASE,{},['lights.tall'])),/required channel/);});
test('duplicate JSON observation keys are refused',()=>{const f=fixture(),s=snapshot().toString().replace('{"schema":1,','{"schema":1,"schema":1,');assert.throws(()=>f.a.stage(Buffer.from(s)),/Duplicate JSON key/);});
test('source expiry is checked again immediately before native draw',()=>{const f=fixture();f.a.stage(snapshot(BASE-89900));f.tick(3);assert.throws(()=>f.a.beforeDraw(0,wire),/Expired/);});
test('translation does not excuse a newly expired observation',()=>{const f=fixture();f.a.stage(snapshot(BASE-89900));assert.throws(()=>f.a.beforeDraw(0,(s,t)=>{f.tick(3);return wire(s,t);}),/Expired/);});
test('source expiry after native encoding refuses the payload',()=>{const f=fixture();f.a.stage(snapshot(BASE-89900));const d=f.a.beforeDraw(0,wire);f.tick(3);assert.throws(()=>f.encode(0,d),/Expired/);});
test('optional colour expiry preserves safe refusal evidence; absence stays admissible',()=>{
 const f=fixture(),value=JSON.parse(snapshot()),expiry=BASE+100;
 value.records.push({schema:1,channel:'cheerlights.color',value:'#123456',source:roomSource('cheerlights.color'),observed_at:new Date(expiry-90000).toISOString(),expires_at:expiry});
 f.a.stage(Buffer.from(JSON.stringify(value)));const d=f.a.beforeDraw(0,wire);f.tick(3);
 assert.throws(()=>f.encode(0,d),error=>{
  assert.equal(error.message,'Expired or uncertain source state');
  assert.deepEqual(error.freshness.expired,[{channel:'cheerlights.color',expires_at:expiry}]);
  assert.match(error.freshness.observation_sha256,/^[a-f0-9]{64}$/);
  assert(!JSON.stringify(error.freshness).includes('#123456'));
  return true;
 });
 const g=fixture();g.a.stage(snapshot());g.encode(0,g.a.beforeDraw(0,wire));
});
test('same-clock cumulative1ms slew refusal is retained',()=>{const f=fixture();f.a.stage(snapshot());f.time.wall+=2;assert.throws(()=>f.a.beforeDraw(0,wire),/Clock discontinuity/);});
test('regressing or conflicting source values are refused',()=>{const f=fixture();f.a.stage(snapshot());assert.throws(()=>f.a.stage(snapshot(BASE,{'lights.tall':'off'})),/Replayed or conflicting/);});
test('changed native state bytes cannot be relabelled as an encoded frame',()=>{const f=fixture();f.a.stage(snapshot());f.a.beforeDraw(0,wire);assert.throws(()=>f.a.encoded({sequence:0,payload:Buffer.from([1]),keyframe:true,stateWireSha256:'b'.repeat(64)}),/binding changed/);});
test('wrong native timeline is refused before drawing',()=>{const f=fixture();f.a.stage(snapshot());assert.throws(()=>f.a.beforeDraw(0,(s,t)=>wire(s,t+.05)));});
test('late native output and wrong target acknowledgements fail closed',()=>{
 const f=fixture();f.a.stage(snapshot());const d=f.a.beforeDraw(0,wire);f.tick(41);assert.throws(()=>f.encode(0,d),/Late|cadence/);
 const g=fixture();g.a.stage(snapshot());g.encode(0,g.a.beforeDraw(0,wire));assert.throws(()=>g.a.targetAck({sequence:0,pts_us:1,lag_ms:0}),/target ACK/);
});
test('finish refuses incomplete media rather than treating startup as delivery',()=>{const f=fixture();assert.throws(()=>f.a.finish(12000),/All finite/);});
test('20fps codec packet FIFO preserves exact payloads with fragmented/coalesced pipes',()=>{
 const seen=[],inbox=new Native20PacketInbox({onPacket:p=>seen.push(p)}),a=Buffer.from([0,0,1,0x65,7]),b=Buffer.from([0,0,1,0x41,8]);
 const meta=(i,p)=>`0, ${i}, ${i}, 1, ${p.length}, 0x${adler0(p).toString(16)}\n`;
 inbox.metadata(Buffer.from('#tb 0: 1/20\n'+meta(0,a).slice(0,8)));for(const byte of Buffer.concat([a,b]))inbox.video(Buffer.from([byte]));inbox.metadata(Buffer.from(meta(0,a).slice(8)+meta(1,b)));
 assert.deepEqual(seen.map(p=>p.payload),[a,b]);assert.deepEqual(inbox.finish(2),{frames:2,bytes:a.length+b.length});
});
test('packet FIFO rejects old10fps, wrong checksums, reordered metadata and leftovers',()=>{
 assert.throws(()=>new Native20PacketInbox({onPacket(){}}).metadata(Buffer.from('#tb 0: 1/10\n')),/20fps/);
 const make=()=>{const i=new Native20PacketInbox({onPacket(){}});i.metadata(Buffer.from('#tb 0: 1/20\n'));return i;};
 const a=make();a.video(Buffer.from([1]));assert.throws(()=>a.metadata(Buffer.from('0, 0, 0, 1, 1, 0x0\n')),/checksum/);
 assert.throws(()=>make().metadata(Buffer.from('0, 1, 1, 1, 1, 0x0\n')),/Ordered DTS/);
 const c=make();c.video(Buffer.from([1]));assert.throws(()=>c.finish(0),/Unaccounted video/);
});
