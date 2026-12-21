// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only: framing, verifier-child environment and launch guards.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile,mkdtemp,mkdir,symlink,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {encodePacket,PacketDecoder,MAX_ENCODED_BYTES} from '../../scripts/browser-room-transport.mjs';
import {localVideoPackets,localFrameWriter} from './local-frame-packets.mjs';
import {verifierEnvironment} from './verifier-environment.mjs';
import {runCommand} from './finite-io.mjs';
import {liveWorkWindowMs,liveShutdownReserveMs} from './live-shutdown-budget.mjs';
import {requireContainedPath} from './contained-path.mjs';
import {knownHostName} from './ssh-known-host.mjs';
const code=name=>readFile(new URL(name,import.meta.url),'utf8');

test('maximum encoded frame and observation retain separate original-cap wire packets in JS and Python',async()=>{
 const frame={header:{sequence:0,pts_us:0,observation_sha256:'exact'},observationBytes:Buffer.alloc(16384,32),payload:Buffer.alloc(MAX_ENCODED_BYTES)};
 const packets=localVideoPackets(frame),wire=packets.map(p=>encodePacket(p.header,p.payload));
 for(let i=0;i<2;i++){const decoder=new PacketDecoder(),decoded=decoder.push(wire[i]);assert.equal(decoded.payload.length,packets[i].payload.length);}
 const python=`import sys,json\nsys.path.insert(0,sys.argv[1])\nimport browser_room_transport as t\na,x=t.read_packet(sys.stdin.buffer)\nb,y=t.read_packet(sys.stdin.buffer)\nassert a['kind']=='local_observation' and b['kind']=='local_video' and a['video']==b['video']\nassert len(x)==16384 and len(y)==t.MAX_ENCODED_BYTES\nprint('bounded-pair')`;
 const result=await runCommand('python3',['-E','-B','-c',python,new URL('../../scripts/guest/',import.meta.url).pathname],{input:Buffer.concat(wire),timeout:10000});
 assert.equal(result.status,0,result.stderr.toString());assert.equal(result.stdout.toString().trim(),'bounded-pair');
 assert.throws(()=>localVideoPackets({...frame,payload:Buffer.alloc(MAX_ENCODED_BYTES+1)}));
 assert.throws(()=>localVideoPackets({...frame,observationBytes:Buffer.alloc(16385)}));
});
test('concurrent submissions cannot interleave paired packets or continue after a write failure',async()=>{
 const seen=[],write=localFrameWriter(async h=>{await Promise.resolve();seen.push([h.kind,h.video.sequence]);});
 const frame=i=>({header:{sequence:i},observationBytes:Buffer.from('{}'),payload:Buffer.from('video')});
 await Promise.all([0,1,2,3].map(i=>write(frame(i))));
 assert.deepEqual(seen,[0,1,2,3].flatMap(i=>[['local_observation',i],['local_video',i]]));
 let calls=0;const fail=localFrameWriter(async()=>{calls++;throw Error('refused');});
 await assert.rejects(fail(frame(0)),/refused/);await assert.rejects(fail(frame(1)),/refused/);assert.equal(calls,1);
});
test('Python receiver refuses unpaired observations and never ACKs rejected or short writes',async()=>{
 const result=await runCommand('python3',['-E','-B',new URL('./test-local-media-ack.py',import.meta.url).pathname],{timeout:10000});
 assert.equal(result.status,0,result.stderr.toString());assert.match(result.stderr.toString(),/Ran 5 tests/);
});
test('verifier children get no inherited Python or Node interpreter controls',async()=>{
 const poisoned={...process.env,PYTHONOPTIMIZE:'1',PYTHONPATH:'/not-admitted',PYTHONINSPECT:'1',NODE_OPTIONS:'--not-a-real-option',NODE_PATH:'/not-admitted',KEEP_BOUND_VALUE:'retained'};
 const env=verifierEnvironment(poisoned);assert.equal(env.KEEP_BOUND_VALUE,'retained');assert.equal(poisoned.PYTHONOPTIMIZE,'1');
 const check="import os,sys;assert not sys.flags.optimize;assert not any(k.startswith('PYTHON') or k in ('NODE_OPTIONS','NODE_PATH') for k in os.environ);assert os.environ['KEEP_BOUND_VALUE']=='retained';print('clean-child')";
 const child=await runCommand('python3',['-c',check],{env,timeout:5000});assert.equal(child.status,0,child.stderr.toString());assert.equal(child.stdout.toString().trim(),'clean-child');
 for(const name of ['guarded-unit.mjs','live-production-authority.mjs'])assert.match(await code('./'+name),/env:verifierEnvironment\(\)/);
 for(const name of ['stage-native-scene-peer.py','native-live-sender.py']){
  const source=await code('./'+name),assignment=source.split('\n').find(line=>line.trim().startsWith('verifier_env=')).trim();
  assert.match(source,/env=verifier_env/);
  const driver='import os,subprocess,sys\n'+assignment+'\nsubprocess.run([sys.executable,"-c",'+JSON.stringify(check)+'],env=verifier_env,check=True)';
  const result=await runCommand('python3',['-E','-B','-c',driver],{env:poisoned,timeout:5000});assert.equal(result.status,0,result.stderr.toString());
 }
});
test('insufficient shutdown lifetime refuses before external source or worker launch',async()=>{
 const reserve=liveShutdownReserveMs(10);for(const left of [0,1,reserve-1,reserve])assert.throws(()=>liveWorkWindowMs(left,0,10),/Insufficient/);
 assert.equal(liveWorkWindowMs(reserve+1000,0,10),1000);
 const controller=await code('./run-native-live-trial.mjs');assert(controller.indexOf('liveWorkWindowMs(selected.cutoffMonoMs')<controller.indexOf('await verifySourceWindow'));
 assert.doesNotMatch(controller,/Math.max\(1,selected.cutoffMonoMs/);
});
test('future paths require a real canonical root and existing canonical parent',async()=>{
 const base=await mkdtemp(join(tmpdir(),'ambient-root-ci-')),root=join(base,'root');await mkdir(root);await symlink(root,join(base,'alias'));
 assert.throws(()=>requireContainedPath(join(base,'alias','new.json'),join(base,'alias'),{future:true}));
 assert.throws(()=>requireContainedPath(join(base,'missing','new.json'),join(base,'missing'),{future:true}));
 await mkdir(join(root,'nested'));await writeFile(join(root,'nested','result.json'),'{}');
 assert.equal(requireContainedPath(join(root,'nested','result.json'),root,{nested:true}),join(root,'nested','result.json'));
 const worker=await code('./prepare-native-worker.mjs');assert(worker.indexOf('requireContainedPath(priorProofPath,root,{nested:true})')<worker.indexOf('raw=await readFile(priorProofPath)'));
});
test('SSH known-host spelling follows the effective signed port',()=>{
 assert.equal(knownHostName('192.0.2.1',22),'192.0.2.1');assert.equal(knownHostName('192.0.2.1',22222),'[192.0.2.1]:22222');
 assert.equal(knownHostName('2001:db8::1',22),'2001:db8::1');assert.equal(knownHostName('2001:db8::1',2222),'[2001:db8::1]:2222');
 for(const port of [0,65536,NaN,'22'])assert.throws(()=>knownHostName('host',port));
});
