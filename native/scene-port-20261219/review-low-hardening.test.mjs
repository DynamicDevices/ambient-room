// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Mandatory CI only. No systemd, source connection, credential or sender launch.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {LIVE_INTERPRETER_UNSET,requireAddressFamilies,requireCleanLiveEnvironment,requireRunningLiveUnit,liveCpuContract,requireCpuMax} from './live-unit-contract.mjs';
import {sourceOnlyPeer,sourceClosure} from './source-only-peer.mjs';
import {nonMultiplexedSshArgs} from './local-source-connection.mjs';
import {digest} from './guarded-unit.mjs';

test('one-CPU default and separately signed two-CPU selection stay exact',async()=>{
 assert.deepEqual(liveCpuContract({properties:{CPUQuotaPerSecUSec:'1s'}}),{percent:100,perSecond:'1s'});
 for(const percent of [100,200]){
  assert.deepEqual(liveCpuContract({cpu_quota_percent:percent,properties:{CPUQuotaPerSecUSec:(percent/100)+'s'}}),{percent,perSecond:(percent/100)+'s'});
  requireCpuMax((percent*1000)+' 100000',percent);
  for(const raw of ['max 100000','100000 0','0 100000','300000 100000','100000','100000 100000 extra',((300-percent)*1000)+' 100000'])assert.throws(()=>requireCpuMax(raw,percent));
 }
 for(const percent of [null,true,'200',0,150,300])assert.throws(()=>liveCpuContract({cpu_quota_percent:percent,properties:{CPUQuotaPerSecUSec:'2s'}}));
 assert.throws(()=>liveCpuContract({properties:{CPUQuotaPerSecUSec:'2s'}}));
 assert.throws(()=>liveCpuContract({cpu_quota_percent:200,properties:{CPUQuotaPerSecUSec:'1s'}}));
 const worker=await readFile(new URL('./guarded-unit.mjs',import.meta.url),'utf8');
 assert.match(worker,/production\?liveCpuContract\(production\.trial\.unit\):\{percent:100,perSecond:'1s'\}/);
 assert.match(worker,/requireCpuMax\(await readFile\(cg\+'\/cpu.max','utf8'\),cpuLimit.percent\)/);
});

test('systemd family order is immaterial but the signed family set stays exact',async()=>{
 const expected='AF_UNIX AF_INET AF_INET6';
 requireAddressFamilies('AF_INET AF_INET6 AF_UNIX',expected);
 requireAddressFamilies('AF_UNIX','AF_UNIX');
 for(const actual of ['AF_UNIX','AF_INET AF_UNIX','AF_UNIX AF_INET AF_INET6 AF_PACKET','',undefined])assert.throws(()=>requireAddressFamilies(actual,expected));
 assert.throws(()=>requireAddressFamilies('AF_UNIX AF_INET','AF_UNIX'));
 const invocation='a'.repeat(32),unit={name:'ambient-room-native-live-ci.service',properties:{RestrictAddressFamilies:expected,MemoryMax:'536870912'}};
 const state={RestrictAddressFamilies:'AF_INET AF_INET6 AF_UNIX',MemoryMax:'536870912',ActiveState:'active',SubState:'running',MainPID:'123',InvocationID:invocation,ControlGroup:'/user.slice/'+unit.name};
 requireRunningLiveUnit(state,unit,{invocation});
 assert.throws(()=>requireRunningLiveUnit({...state,MemoryMax:'1073741824'},unit,{invocation}));
 assert.throws(()=>requireRunningLiveUnit({...state,RestrictAddressFamilies:expected+' AF_PACKET'},unit,{invocation}));
 const guarded=await readFile(new URL('./guarded-unit.mjs',import.meta.url),'utf8');
 assert.match(guarded,/requireAddressFamilies\(state\.RestrictAddressFamilies,families\)/);
});
import {runCommand} from './finite-io.mjs';
const code=name=>readFile(new URL(name,import.meta.url),'utf8');

test('production unit signs, clears and rechecks inherited Node controls',async()=>{
 assert.throws(()=>requireCleanLiveEnvironment({}));
 assert.throws(()=>requireCleanLiveEnvironment({UnsetEnvironment:'NODE_PATH'}));
 const properties={UnsetEnvironment:LIVE_INTERPRETER_UNSET};requireCleanLiveEnvironment(properties);
 const unit={name:'fixture.service',properties};
 const state={...properties,ActiveState:'active',SubState:'running',MainPID:'123',ControlGroup:'/fixture.service',InvocationID:'a'.repeat(32)};
 requireRunningLiveUnit(state,unit,{invocation:state.InvocationID});
 assert.throws(()=>requireRunningLiveUnit({...state,UnsetEnvironment:''},unit,{invocation:state.InvocationID}));
 const env={...process.env,NODE_OPTIONS:'--not-a-real-option',NODE_PATH:'/not-admitted'};
 for(const name of LIVE_INTERPRETER_UNSET.split(' '))delete env[name];
 const r=await runCommand(process.execPath,['-e',"if('NODE_OPTIONS' in process.env||'NODE_PATH' in process.env)process.exit(1)"],{env,timeout:5000});assert.equal(r.status,0,r.stderr.toString());
 assert.match(await code('./guarded-unit.mjs'),/'UnsetEnvironment='\+LIVE_INTERPRETER_UNSET/);
 assert.match(await code('./live-production-authority.mjs'),/requireCleanLiveEnvironment\(p\)/);
 const sender=await code('./native-live-sender.py');
 assert.match(sender,/unit\['properties'\]\['UnsetEnvironment'\]=='NODE_OPTIONS NODE_PATH'/);
 assert.match(sender,/not any\(key in os.environ for key in \('NODE_OPTIONS','NODE_PATH'\)\)/);
});

test('stager Node verifier passes the sanitized environment and every SSH call disables multiplexing',async()=>{
 const path=new URL('./stage-native-scene-peer.py',import.meta.url).pathname;
 const script=`import ast,sys
t=ast.parse(open(sys.argv[1]).read());nodes=[];ssh=[]
for n in ast.walk(t):
 if not isinstance(n,ast.Call) or not n.args or not isinstance(n.args[0],ast.List):continue
 items=n.args[0].elts
 if isinstance(n.func,ast.Attribute) and n.func.attr=='check_output' and items and isinstance(items[0],ast.Name) and items[0].id=='node':nodes.append(n)
for n in ast.walk(t):
 if isinstance(n,ast.List) and n.elts and isinstance(n.elts[0],ast.Constant) and n.elts[0].value=='ssh':ssh.append(n)
assert len(nodes)==1 and any(k.arg=='env' and isinstance(k.value,ast.Name) and k.value.id=='verifier_env' for k in nodes[0].keywords)
assert len(ssh)==3 and all(any(isinstance(i,ast.Starred) and isinstance(i.value,ast.Name) and i.value.id=='SSH_NO_MULTIPLEX' for i in n.elts) for n in ssh)
v=next(n.value for n in t.body if isinstance(n,ast.Assign) and any(isinstance(i,ast.Name) and i.id=='SSH_NO_MULTIPLEX' for i in n.targets))
assert ast.literal_eval(v)==['-o','ControlMaster=no','-o','ControlPath=none']
print('stager environment and SSH contract passed')`;
 const r=await runCommand('python3',['-I','-S','-E','-B','-c',script,path],{timeout:5000});assert.equal(r.status,0,r.stderr.toString());
 assert.deepEqual(nonMultiplexedSshArgs(['-G','fixture']),['-o','ControlMaster=no','-o','ControlPath=none','-G','fixture']);
 const source=await code('./local-source-connection.mjs');
 assert.match(source,/runCommand\(tool,tool==='ssh'\?nonMultiplexedSshArgs\(args\):args/);
 assert.match(source,/sourceSsh=grant=>nonMultiplexedSshArgs\(/);
});

test('generated peer admits only the selected closure subject',async()=>{
 const subject='codex-thread:aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
 const original=await code('../../scripts/guest/browser-room-peer.py');
 const generated=await sourceOnlyPeer(original,subject);
 const closure=sourceClosure({mode:'ten-minute-qualification',subject,files:{}});
 const script=`import ast,json,sys
source,closure=json.load(sys.stdin);t=ast.parse(source)
f=next(n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=='admitted_grant')
scope={};exec(compile(ast.Module(body=[f],type_ignores=[]),'fixture.py','exec'),scope)
assert scope['admitted_grant'](closure)
closure['subject']='codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e'
assert not scope['admitted_grant'](closure)
print('exact selected subject passed')`;
 const r=await runCommand('python3',['-I','-S','-E','-B','-c',script],{input:JSON.stringify([generated,closure]),timeout:5000});assert.equal(r.status,0,r.stderr.toString());
 assert.equal(closure.proposal_sha256,digest);
 await assert.rejects(sourceOnlyPeer(original,'not-a-subject'));
 await assert.rejects(sourceOnlyPeer(original+"\n# 'codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e'",subject));
 assert.match(await code('./prepare-native-live-trial.mjs'),/sourceOnlyPeer\(raw.toString\(\),grant.authority.subject\)/);
});

test('actual result-finalization branch refuses completion without a validated broadcast receipt',async()=>{
 const source=await code('./run-native-live-trial.mjs');
 const start=source.indexOf('result.broadcast_attempted=await readBroadcastAttempt');
 const end=source.indexOf('result.acknowledged_frames=',start);assert(start>=0&&end>start);
 const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor;
 const finalize=new AsyncFunction('result','readBroadcastAttempt','out','digest','trial',source.slice(start,end));
 for(const attempt of [true,false,null]){
  const result={complete:true};await finalize(result,async()=>attempt,'fixture',digest,{unit:{name:'fixture'},destination:{event_id:'fixture'}});
  assert.equal(result.broadcast_attempted,attempt);assert.equal(result.complete,attempt===true);
 }
 const failed={complete:false};await finalize(failed,async()=>true,'fixture',digest,{unit:{name:'fixture'},destination:{event_id:'fixture'}});assert.equal(failed.complete,false);
});

test('PyAV loads only manifest-bound source and native extensions under isolated startup',async()=>{
 const r=await runCommand('python3',['-I','-S','-E','-B',new URL('./test-bound-pyav-import.py',import.meta.url).pathname],{timeout:10000});
 assert.equal(r.status,0,r.stderr.toString());assert.match(r.stderr.toString(),/Ran 3 tests/);
 assert.doesNotMatch(await code('./local-media-peer.py'),/sys.path.append\(str\(site\)\)/);
});
