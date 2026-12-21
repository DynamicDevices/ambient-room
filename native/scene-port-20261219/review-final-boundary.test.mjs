// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only; no source connection, GPU, real authority or network calls.
import assert from 'node:assert/strict';
import test from 'node:test';
import {runCommand} from './finite-io.mjs';
import {strictUtc,requireSourceWindow} from './source-window.mjs';
import {requireRetainedProof} from './retained-proof.mjs';
import {requirePublicGoLiveProof} from './live-production-authority.mjs';
import {readFile,mkdtemp,mkdir,writeFile} from 'node:fs/promises';
import {tmpdir,hostname,userInfo} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';

test('full production verifier and Go-live composition reject incomplete signed schema and proof',async()=>{
 // Test-only module copy: fake verifier/canonicaliser/systemd responses, never
 // real authority or process/network operations. Production has no mock switch.
 const root=await mkdtemp(join(tmpdir(),'ambient-public-order-ci-')),out=root+'/output',proposals=root+'/proposals';
 await mkdir(out);await mkdir(proposals);
 const hash=b=>createHash('sha256').update(b).digest('hex'),canonical=Buffer.from('CI fake canonical signature'),digest=hash(canonical);
 const binding=async(name,text)=>{const path=root+'/'+name;await writeFile(path,text);return{path,sha256:hash(text)};};
 const bootstrap=await binding('bootstrap.py','fixture'),controller=await binding('controller.mjs','fixture'),node=await binding('node','fixture'),cipher=await binding('cipher','not-a-credential');
 const evidence={};for(const [key,name]of [['state','studio-preflight-state.txt'],['screenshot','studio-preflight.png']]){const path=out+'/'+name;await writeFile(path,'fixture');evidence[key]={path,sha256:hash('fixture')};}
 const studioPath=out+'/studio-preflight.json';await writeFile(studioPath,'{}');
 const ca={path:'/etc/ssl/certs/ca-certificates.crt',sha256:hash(await readFile('/etc/ssl/certs/ca-certificates.crt'))};
 const machine={path:'/etc/machine-id',sha256:hash(await readFile('/etc/machine-id'))};
 const launcher={...bootstrap,controller:controller.path,node:node.path,receipt:out+'/pre-import-verified.json'};
 const configPath=out+'/worker-config.json',proposal=proposals+'/trial.json',subject='codex-thread:00000000-0000-0000-0000-000000000000';
 const config={output:out,execution_subject:subject,live_production:{proposal},live_launcher:launcher,sources:Object.fromEntries([bootstrap,controller,node,ca].map(b=>[b.path,b.sha256])),shutdown_budget:import.meta.dirname+'/live-shutdown-budget.json'};
 const raw=JSON.stringify(config);await writeFile(configPath,raw);
 const now=Date.now(),iso=offset=>new Date(now+offset).toISOString(),invocation='b'.repeat(32);
 const properties={ActiveState:'active',SubState:'running',CPUQuotaPerSecUSec:'1s',MemoryMax:'536870912',MemorySwapMax:'0',TasksMax:'32',KillMode:'control-group',Restart:'no',LimitCORE:'0',RestrictAddressFamilies:'AF_UNIX AF_INET AF_INET6',UnsetEnvironment:'NODE_OPTIONS NODE_PATH'};
 const unit={name:'ambient-room-native-live-ci.service',runtime_seconds:300,stop_seconds:10,properties};
 const trial={actor:{host:hostname(),user:userInfo().username,uid:process.getuid(),subject},configuration:{path:configPath,sha256:hash(raw)},source_closure:config.sources,launcher,controller,maximum_seconds_including_shutdown:600,automatic_restart:false,source_review_and_required_ci_passed:true,protected_integration_complete:true,network_change_approved:true,posture_review:{...await binding('posture.md','fixture')},destination:{ingestion_host:'a.rtmps.youtube.com',port:443,visibility:'unlisted',event_id:'event123456',channel_id:'channel'},accepted_content_and_privacy_preserved:true,verification_order:'studio-before-ingest-public-before-go-live',go_live_requires_public_proof:true,studio_preflight:{path:studioPath,sha256:hash('{}')},studio_evidence:evidence,post_ingest_verification:{intent:out+'/public-credit-intent.json',studio_observation:out+'/studio-ingest-observed.json',receipt:out+'/public-credit-result.json'},audience_credit:'h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/',public_credit_readback:{url:'https://www.youtube.com/watch?v=event123456',method:'GET',credentials:false,maximum_bytes:4194304},ca_file:ca,machine_id:machine,start_not_before_utc:iso(-1000),cutoff_utc:iso(300000),unit,credential:{name:'stream-key',destination_event_id:'event123456',path:'/run/user/1000/credentials/'+unit.name+'/stream-key',encrypted_blob:cipher}};
 const grant={proposal_sha256:digest,authority:{subject,signature_namespace:'briar-ambient-native-live-trial',expires_at:iso(600000)},resources:{native_live_trial:trial,source_window:{current_window:{restore_start_at:iso(900000),expires_at:iso(1000000)}}}};
 const state={...properties,InvocationID:invocation,MainPID:'123',ControlGroup:'/user.slice/'+unit.name,ActiveEnterTimestampMonotonic:String(process.hrtime.bigint()/1000n-1000000n)};
 const data=s=>'data:text/javascript;base64,'+Buffer.from(s).toString('base64');
 const finite=data(`export async function runCommand(path){if(path==='/ci-verifier')return{status:0,stdout:Buffer.from(${JSON.stringify('VERIFIED_PROPOSAL_SHA256='+digest+'\n')})};if(path==='/usr/bin/jq')return{status:0,stdout:Buffer.from('CI fake canonical signature')};if(path==='/usr/bin/systemctl')return{status:0,stdout:Buffer.from(${JSON.stringify(Object.entries(state).map(([k,v])=>k+'='+v).join('\n'))})};throw Error('unexpected CI operation');}`);
 const selection=data(`export const authorityVerifier='/ci-verifier',proposalDirectory=${JSON.stringify(proposals+'/')};`);
 let source=await readFile(new URL('./live-production-authority.mjs',import.meta.url),'utf8');
 source=source.replaceAll("'./finite-io.mjs'",JSON.stringify(finite)).replaceAll("'./runtime-selection.mjs'",JSON.stringify(selection)).replace(/from '(\.\/[^']+)'/g,(_,p)=>'from '+JSON.stringify(pathToFileURL(join(import.meta.dirname,p)).href)).replaceAll('import.meta.dirname',JSON.stringify(import.meta.dirname));
 const module=await import(data(source));
 await writeFile(proposal,JSON.stringify(grant));
 assert.equal((await module.verifyLiveProduction(configPath,{phase:'supervisor',invocation})).digest,digest);
 for(const change of [{verification_order:'old'},{go_live_requires_public_proof:false},{studio_preflight:undefined},{studio_evidence:{}},{post_ingest_verification:{}}]){
  await writeFile(proposal,JSON.stringify({...grant,resources:{...grant.resources,native_live_trial:{...trial,...change}}}));
  await assert.rejects(module.verifyLiveProduction(configPath,{phase:'supervisor',invocation}));
 }
 await writeFile(proposal,JSON.stringify(grant));
 const startup={proposal_sha256:digest,validated:true,controller_pid:456,worker:{unit:unit.name,state}};
 const proof={proposal_sha256:digest,verified:true,event_id:'event123456',channel_id:'channel',controller_pid:456,worker_invocation:invocation,description_sha256:'c'.repeat(64),checked_at:Date.now()/1000};
 await writeFile(out+'/live-startup.json',JSON.stringify(startup));await writeFile(out+'/public-credit-result.json',JSON.stringify(proof));
 assert.equal((await module.verifyPublicGoLiveProof(configPath)).verified,true);
 for(const change of [{verified:false},{event_id:'wrong'},{worker_invocation:'a'.repeat(32)},{checked_at:0}]){
  await writeFile(out+'/public-credit-result.json',JSON.stringify({...proof,...change}));
  await assert.rejects(module.verifyPublicGoLiveProof(configPath));
 }
 await writeFile(out+'/public-credit-result.json',JSON.stringify(proof));
 await writeFile(out+'/live-startup.json',JSON.stringify({...startup,controller_pid:789}));
 await assert.rejects(module.verifyPublicGoLiveProof(configPath));
});

test('Go live requires actual fresh public proof and the same running invocation',()=>{
 const digest='a'.repeat(64),invocation='b'.repeat(32);
 const trial={go_live_requires_public_proof:true,destination:{event_id:'event123456',channel_id:'channel'},unit:{name:'owned.service'}};
 const state={ActiveState:'active',SubState:'running',MainPID:'123',InvocationID:invocation};
 const startup={proposal_sha256:digest,validated:true,controller_pid:456,worker:{unit:'owned.service',state}};
 const proof={verified:true,proposal_sha256:digest,event_id:'event123456',channel_id:'channel',controller_pid:456,description_sha256:'c'.repeat(64),worker_invocation:invocation,checked_at:100};
 requirePublicGoLiveProof(trial,digest,proof,startup,state,{now:101});
 for(const invalid of [null,{}, {...proof,verified:false},{...proof,event_id:'wrong'},{...proof,channel_id:'wrong'},{...proof,proposal_sha256:'wrong'},{...proof,checked_at:-100},{...proof,worker_invocation:'d'.repeat(32)},{...proof,controller_pid:789}]){
  assert.throws(()=>requirePublicGoLiveProof(trial,digest,invalid,startup,state,{now:101}));
 }
 assert.throws(()=>requirePublicGoLiveProof(trial,digest,proof,startup,{...state,ActiveState:'inactive'},{now:101}));
});

test('source availability ends when restoration starts, not when it completes',()=>{
 const window={restore_start_at:'2026-12-22T13:55:00Z',expires_at:'2026-12-22T14:00:00Z'};
 const now=strictUtc('2026-12-22T13:40:00Z');
 requireSourceWindow(window,{now,cutoffUtc:'2026-12-22T13:50:00Z'});
 for(const cutoffUtc of ['2026-12-22T13:54:00Z','2026-12-22T14:00:00Z'])assert.throws(()=>requireSourceWindow(window,{now,cutoffUtc}));
 assert.throws(()=>requireSourceWindow(window,{now:strictUtc(window.restore_start_at)}));
 for(const value of ['2026-12-22T13:55:00','2026-12-22T13:55:00+00:00','2026-02-31T13:55:00Z','not a date'])assert.throws(()=>strictUtc(value));
});
test('retained proof requires successful nested work and an exact executable/tool binding',()=>{
 const hash='a'.repeat(64),toolHash='b'.repeat(64),binary='/proof/renderer';
 const fixture=()=>({schema:1,complete:true,sources:{'/proof/source.cpp':hash},
  build:{complete:true,cleanup_accepted:true,tool:'/usr/bin/c++',tool_sha256:toolHash,candidate_sha256:hash,args:['source.cpp','-o',binary]},
  native:{complete:true,cleanup_accepted:true,tool:binary,tool_sha256:hash,args:[]},
  decode:{complete:true,cleanup_accepted:true,tool:'/usr/bin/ffmpeg',tool_sha256:toolHash,args:[]}});
 requireRetainedProof(fixture());
 for(const name of ['build','native','decode'])for(const field of ['complete','cleanup_accepted']){const proof=fixture();proof[name][field]=false;assert.throws(()=>requireRetainedProof(proof));}
 const wrong=fixture();wrong.native.tool_sha256=toolHash;assert.throws(()=>requireRetainedProof(wrong));
 const output=fixture();output.build.args[2]='/other/renderer';assert.throws(()=>requireRetainedProof(output));
 const missing=fixture();delete missing.decode;assert.throws(()=>requireRetainedProof(missing));
});
test('bootstrap, startup-hook and public-credit fixtures run without credentials or network',async()=>{
 const path=new URL('./test-pre-import-launcher.py',import.meta.url).pathname;
 const result=await runCommand('python3',['-I','-S','-B',path],{timeout:10000});
 assert.equal(result.status,0,result.stderr.toString());assert.match(result.stderr.toString(),/Ran 10 tests/);
});
