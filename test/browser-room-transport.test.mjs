// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {LIVE_ROOM_CHANNELS,roomSource} from '../public/room-contract.js';
import {clockBounds,remoteNowBounds,freshObservation,encodePacket,PacketDecoder,VideoAdmission,MAX_ENCODED_BYTES,videoBatch} from '../scripts/browser-room-transport.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex'),source='a'.repeat(64),at=1700000000000;
const bytes=Buffer.from(JSON.stringify({schema:1,records:Object.keys(LIVE_ROOM_CHANNELS).map(channel=>({schema:1,channel,value:'unknown',source:roomSource(channel),observed_at:new Date(at).toISOString(),expires_at:at+90000}))}));
const now={earliest:at+100,latest:at+110},payload=Buffer.from([0,0,0,1,0x65]);
const header=(sequence=0)=>({schema:1,kind:'video',sequence,pts_us:sequence*50000,duration_us:50000,keyframe:sequence===0,source_sha256:source,observation_sha256:sha(bytes),payload_sha256:sha(payload)});

test('one/four-frame JavaScript batches round trip through Python with exact bounds',()=>{
 const packets=[1,4].map(count=>{
  const batch=videoBatch(Array.from({length:count},(_,i)=>({header:header(i),payload})));
  return encodePacket(batch.header,batch.payload).toString('base64');
 });
 const code="import base64,io,json,sys\nfrom browser_room_transport import read_packet,video_batch\nresult=[]\nfor raw in json.load(sys.stdin):\n h,p=read_packet(io.BytesIO(base64.b64decode(raw)));rows=video_batch(h,p);result.append([[v['sequence'],b.hex()] for v,b in rows])\n for bad in [p+b'x',p[:-1]]:\n  try:video_batch(h,bad);raise AssertionError('bad length accepted')\n  except ValueError:pass\nprint(json.dumps(result))";
 const actual=spawnSync('python3',['-B','-c',code],{cwd:new URL('../scripts/guest/',import.meta.url),input:JSON.stringify(packets),encoding:'utf8',timeout:10000,maxBuffer:4096});
 assert.equal(actual.status,0,actual.stderr);assert.deepEqual(JSON.parse(actual.stdout),[1,4].map(count=>Array.from({length:count},(_,i)=>[i,payload.toString('hex')])));
 for(const frames of [[],Array.from({length:5},()=>({header:header(),payload})),[{header:header(),payload:Buffer.alloc(MAX_ENCODED_BYTES+1)}]])assert.throws(()=>videoBatch(frames));
});

test('both parsers reject duplicate keys, escaped aliases and non-UTF8 JSON',()=>{
 const raw=[Buffer.from('{"x":1,"x":2}'),Buffer.from('{"x":1,"\\u0078":2}'),Buffer.from('{"a":[{"x":1,"x":2}]}'),Buffer.from('{"x":NaN}'),Buffer.from('{"x":Infinity}'),Buffer.from('\ufeff{"x":1}'),Buffer.from('{"x":1}','utf16le'),Buffer.from([0xff,0xfe,0x7b,0,0x7d,0]),Buffer.from([0xff,0xfe,0,0,0x7b,0,0,0])];
 const packed=raw.map(body=>{const sizes=Buffer.alloc(8);sizes.writeUInt32BE(body.length);return Buffer.concat([sizes,body]);});
 for(const packet of packed)assert.throws(()=>new PacketDecoder().push(packet));
 const duplicate=Buffer.from(bytes.toString().replace('"schema":1','"schema":1,"schema":1'));
 assert.throws(()=>freshObservation(duplicate,now),/Duplicate/);
 const code="import base64,io,json,sys\nfrom browser_room_transport import read_packet\nresult=[]\nfor packet in json.load(sys.stdin):\n try:read_packet(io.BytesIO(base64.b64decode(packet)));result.append(True)\n except (ValueError,UnicodeError):result.append(False)\nprint(json.dumps(result))";
 const actual=spawnSync('python3',['-B','-c',code],{cwd:new URL('../scripts/guest/',import.meta.url),input:JSON.stringify(packed.map(p=>p.toString('base64'))),encoding:'utf8',timeout:10000,maxBuffer:4096});
 assert.equal(actual.status,0,actual.stderr);assert.deepEqual(JSON.parse(actual.stdout),raw.map(()=>false));
 const good=encodePacket({x:'literal braces {,} and quote "',a:[{x:1},{x:2}]});
 assert.deepEqual(new PacketDecoder().push(good).header,{x:'literal braces {,} and quote "',a:[{x:1},{x:2}]});
});

test('large fragmented packets are copied into one bounded allocation',()=>{
 const body=Buffer.alloc(2*1024*1024,65),packet=encodePacket({kind:'large'},body),parser=new PacketDecoder();
 const concat=Buffer.concat;let copies=0,result;
 try{
  Buffer.concat=(...args)=>{copies++;return concat(...args);};
  for(let offset=0;offset<packet.length;offset+=31){const value=parser.push(packet.subarray(offset,offset+31));if(value)result=value;}
 }finally{Buffer.concat=concat;}
 assert.equal(copies,0);assert(result.payload.equals(body));parser.end();
});

test('target rejects older and conflicting observations, retaining colour watermark across absence',()=>{
 const newer=JSON.parse(bytes);for(const row of newer.records){row.observed_at=new Date(at+1).toISOString();row.expires_at=at+90001;}
 const current=Buffer.from(JSON.stringify(newer));
 const absent=Buffer.from(JSON.stringify({...newer,records:newer.records.filter(r=>r.channel!=='cheerlights.color')}));
 for(const variant of ['older','conflict','colour-after-absence']){
  const receiver=new VideoAdmission(source,0);
  const admit=(raw,i)=>receiver.accept({header:{...header(i),observation_sha256:sha(raw)},payload},raw,now,{renderStartedMonoMs:i*50,admittedMonoMs:i*50+1});
  admit(current,0);admit(current,1); // Equal, identical observations remain idempotent.
  let bad=bytes,index=2;
  if(variant==='conflict'){
   const changed=structuredClone(newer);changed.records[0].value='on';bad=Buffer.from(JSON.stringify(changed));
  }
  if(variant==='colour-after-absence'){
   admit(absent,2);index=3;
   const changed=structuredClone(newer);const old=JSON.parse(bytes).records.find(r=>r.channel==='cheerlights.color');
   changed.records=changed.records.map(r=>r.channel==='cheerlights.color'?old:r);bad=Buffer.from(JSON.stringify(changed));
  }
  assert.throws(()=>admit(bad,index),/Regressing/);
  assert.throws(()=>admit(current,index),/failed/);
 }
});

test('JavaScript admission enforces the same finite 320 frames as Python',()=>{
 const receiver=new VideoAdmission(source,0);
 for(let i=0;i<320;i++)receiver.accept({header:header(i),payload},bytes,now,{renderStartedMonoMs:i*50,admittedMonoMs:i*50+1});
 assert.deepEqual(receiver.finish(320),{frames:320,bytes:320*payload.length});
 const excess=new VideoAdmission(source,0);
 for(let i=0;i<320;i++)excess.accept({header:header(i),payload},bytes,now,{renderStartedMonoMs:i*50,admittedMonoMs:i*50+1});
 assert.throws(()=>excess.accept({header:header(320),payload},bytes,now,{renderStartedMonoMs:16000,admittedMonoMs:16001}),/excessive/);
 assert.throws(()=>excess.finish(321));
 assert.throws(()=>new VideoAdmission(source,0).finish(321));
});

test('session origin and global cadence reject fast, late and backward streams',()=>{
 assert.throws(()=>new VideoAdmission(source),/origin/);
 for(const [first,second] of [
  [{renderStartedMonoMs:0,admittedMonoMs:1},{renderStartedMonoMs:0,admittedMonoMs:1}],
  [{renderStartedMonoMs:0,admittedMonoMs:1},{renderStartedMonoMs:2050,admittedMonoMs:2051}],
  [{renderStartedMonoMs:100,admittedMonoMs:101},{renderStartedMonoMs:99,admittedMonoMs:151}],
  [{renderStartedMonoMs:100,admittedMonoMs:150},{renderStartedMonoMs:101,admittedMonoMs:149}],
 ]){
  const gate=new VideoAdmission(source,0);gate.accept({header:header(),payload},bytes,now,first);
  assert.throws(()=>gate.accept({header:header(1),payload},bytes,now,second),/cadence|backward/);
  assert.throws(()=>gate.finish(1),/failed/);
 }
});

test('clock interval retains asymmetric round-trip uncertainty',()=>{
 const clock=clockBounds({sentWallMs:1000,receivedWallMs:1020,sentMonoMs:10,receivedMonoMs:30,remoteWallMs:1110});
 assert.deepEqual(remoteNowBounds(clock,{wallMs:1040,monoMs:50}),{earliest:1129,latest:1151});
 assert.throws(()=>remoteNowBounds(clock,{wallMs:4040,monoMs:50}),/discontinuity/);
 assert.throws(()=>clockBounds({sentWallMs:1000,receivedWallMs:4000,sentMonoMs:10,receivedMonoMs:3010,remoteWallMs:1110}),/uncertainty/);
 assert.throws(()=>remoteNowBounds(null,{wallMs:1,monoMs:1}),/proof/);
});

test('snapshot preserves original bytes and denies expiry on reuse and uncertain clock',()=>{
 const original=Buffer.from(bytes),r=freshObservation(bytes,now,sha(bytes));
 assert.equal(r.snapshot.records[0].observed_at,new Date(at).toISOString());assert(bytes.equals(original));
 assert.throws(()=>freshObservation(bytes,{earliest:at+89999,latest:at+90000}),error=>{
  assert.match(error.message,/Expired/);
  assert.equal(error.freshness.observation_sha256,sha(bytes));
  assert.equal(error.freshness.earliest_ms,at+89999);assert.equal(error.freshness.latest_ms,at+90000);
  assert.equal(error.freshness.expired.length,18);
  assert(error.freshness.expired.every(row=>Object.keys(row).sort().join(',')==='channel,expires_at'&&row.expires_at===at+90000));
  return true;
 });
 assert.throws(()=>freshObservation(bytes,now,'b'.repeat(64)),/identity/);
 assert.throws(()=>freshObservation(Buffer.from('{'),now));
 assert.throws(()=>freshObservation(Buffer.from([0xff]),now));
 assert.throws(()=>freshObservation(Buffer.from(JSON.stringify({schema:1,records:[]})),now),/Complete/);
});

test('framing handles arbitrary pipe fragmentation and rejects incomplete end',()=>{
 const packet=encodePacket(header(),payload),parser=new PacketDecoder();
 for(let i=0;i<packet.length-1;i++)assert.equal(parser.push(packet.subarray(i,i+1)),null);
 const decoded=parser.push(packet.subarray(-1));assert.deepEqual(decoded.header,header());assert(decoded.payload.equals(payload));parser.end();
 const partial=new PacketDecoder();partial.push(packet.subarray(0,7));assert.throws(()=>partial.end(),/truncated/);
});

test('only absent decorative colour is optional; original bytes and all supplied-record checks remain',()=>{
 const original=JSON.parse(bytes),without=channel=>Buffer.from(JSON.stringify({...original,records:original.records.filter(row=>row.channel!==channel)}));
 const partial=without('cheerlights.color'),copy=Buffer.from(partial);
 const checked=freshObservation(partial,now,sha(partial));
 assert.equal(checked.snapshot.records.length,17);assert(partial.equals(copy));
 assert(!checked.snapshot.records.some(row=>row.channel==='cheerlights.color'));
 for(const channel of Object.keys(LIVE_ROOM_CHANNELS).filter(channel=>channel!=='cheerlights.color'))assert.throws(()=>freshObservation(without(channel),now),/Complete/);
 for(const change of [{expires_at:at+100},{source:'ha'},{value:'not-a-colour'}]){
  const bad={...original,records:original.records.map(row=>row.channel==='cheerlights.color'?{...row,...change}:row)};
  assert.throws(()=>freshObservation(Buffer.from(JSON.stringify(bad)),now));
 }
 assert.throws(()=>freshObservation(Buffer.from(JSON.stringify({...original,records:[...original.records,original.records.at(-1)]})),now));
 const admission=new VideoAdmission(source,0),meta={...header(),observation_sha256:sha(partial)};
 assert.deepEqual(admission.accept({header:meta,payload},partial,now,{renderStartedMonoMs:0,admittedMonoMs:1}),{sequence:0,pts_us:0});
 assert.throws(()=>new VideoAdmission(source,0).accept({header:header(),payload},partial,now,{renderStartedMonoMs:0,admittedMonoMs:1}),/identity/);
});

test('real Python target agrees on full, colour-omitted and wrong-channel snapshots',()=>{
 const original=JSON.parse(bytes),omit=channel=>JSON.stringify({...original,records:original.records.filter(row=>row.channel!==channel)});
 const inputs=[bytes.toString(),omit('cheerlights.color'),omit('lights.tall')];
 const code="import json,sys\nfrom browser_room_transport import fresh_observation\nresults=[]\nfor raw in json.load(sys.stdin):\n try:results.append(len(fresh_observation(raw.encode(),1700000000100)['records']))\n except ValueError:results.append(None)\nprint(json.dumps(results))";
 const actual=spawnSync('python3',['-B','-c',code],{cwd:new URL('../scripts/guest/',import.meta.url),input:JSON.stringify(inputs),encoding:'utf8',timeout:10000,maxBuffer:4096});
 assert.equal(actual.status,0);assert.deepEqual(JSON.parse(actual.stdout),[18,17,null]);
});

test('framing fails closed on oversize, invalid UTF8/JSON, arrays and queue overflow',()=>{
 const sizes=Buffer.alloc(8);sizes.writeUInt32BE(16385);assert.throws(()=>new PacketDecoder().push(sizes),/size/);
 sizes.writeUInt32BE(1);sizes.writeUInt32BE(MAX_ENCODED_BYTES+1,4);assert.throws(()=>new PacketDecoder().push(sizes),/size/);
 for(const raw of [Buffer.from('x'),Buffer.from([255]),Buffer.from('[]')]){
  const size=Buffer.alloc(8);size.writeUInt32BE(raw.length);assert.throws(()=>new PacketDecoder().push(Buffer.concat([size,raw])));
 }
 const packet=encodePacket(header(),payload);assert.throws(()=>new PacketDecoder().push(Buffer.concat([packet,packet])),/queued/);
 assert.throws(()=>encodePacket(header(),Buffer.alloc(MAX_ENCODED_BYTES+1)),/guard/);
});

test('video admits exact source, sequential PTS and fresh bound observation only',()=>{
 const admission=new VideoAdmission(source,1),timing={renderStartedMonoMs:1,admittedMonoMs:2001};
 assert.deepEqual(admission.accept({header:header(),payload},bytes,now,timing),{sequence:0,pts_us:0});
 admission.accept({header:header(1),payload},bytes,now,{renderStartedMonoMs:51,admittedMonoMs:2051});assert.deepEqual(admission.finish(2),{frames:2,bytes:10});
 assert.throws(()=>admission.accept({header:header(2),payload},bytes,now,timing),/ended/);
 assert.throws(()=>new VideoAdmission(source,0).finish(3),/Incomplete/);
 const broken=new VideoAdmission(source,0);assert.throws(()=>broken.accept({header:header(1),payload},bytes,now,timing),/reordered/);
 assert.throws(()=>broken.accept({header:header(),payload},bytes,now,timing),/failed/);
 assert.throws(()=>broken.finish(1),/failed/);
});

test('wrong source, corrupted chunks, lag, stale and post-render expiry deny admission',()=>{
 const timing={renderStartedMonoMs:0,admittedMonoMs:10};
 const reject=(change={},data=payload,clock=now,t=timing)=>assert.throws(()=>new VideoAdmission(source,0).accept({header:{...header(),...change},payload:data},bytes,clock,t));
 reject({source_sha256:'b'.repeat(64)});reject({observation_sha256:'c'.repeat(64)});reject({pts_us:1});reject({duration_us:1});reject({keyframe:false});reject({extra:true});
 reject({},Buffer.from([1]));reject({},payload,now,{renderStartedMonoMs:0,admittedMonoMs:2001});
 reject({},payload,{earliest:at+90001,latest:at+90001});reject({},payload,now,{renderStartedMonoMs:10,admittedMonoMs:0});
});
