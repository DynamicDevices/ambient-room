// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only: no GPU, remote observer, source activation or broadcasting.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {liveDeadlines} from './live-deadline.mjs';
import {finishAndCloseSource,ownedSourceStopCode} from './source-cleanup.mjs';
import {sourceClosure} from './source-only-peer.mjs';
import {digest} from './guarded-unit.mjs';
import {requireSignedCa} from './live-production-authority.mjs';
test('TLS trust bundle requires an exact SHA and source-closure binding',()=>{
 const path='/etc/ssl/certs/ca-certificates.crt',sha='a'.repeat(64);
 requireSignedCa({ca_file:{path,sha256:sha}},{[path]:sha});
 for(const [ca,sources]of [[{path},{}],[{path,sha256:'invalid'},{[path]:'invalid'}],
  [{path,sha256:sha},{}],[{path,sha256:sha},{[path]:'b'.repeat(64)}],
  [{path:'/other/ca',sha256:sha},{'/other/ca':sha}]]){
  assert.throws(()=>requireSignedCa({ca_file:ca},sources));
 }
});
const start=Date.parse('2026-12-21T12:00:00Z');
const trial={start_not_before_utc:new Date(start).toISOString(),cutoff_utc:new Date(start+600000).toISOString(),unit:{runtime_seconds:570,stop_seconds:10}};
const authority={expires_at:'2026-12-22T14:00:00Z'};
test('preparation age and DEV expiry are not production clock inputs',()=>{
 const prepared={local_deadline_us:'1',expires_at:'2020-01-01T00:00:00Z'};
 const clock=liveDeadlines(trial,authority,{wallMs:start+1000,monoUs:1000000000n,unitEnteredUs:999000000n});
 Object.assign(prepared,clock);
 assert.equal(prepared.local_deadline_us,'1569000000');
 assert.equal(prepared.live_startup_deadline_us,'1149000000');
 assert.equal(prepared.expires_at,authority.expires_at);
 const prepare=readFileSync(new URL('./prepare-native-live-trial.mjs',import.meta.url),'utf8');
 assert.match(prepare,/delete config\.local_deadline_us;delete config\.expires_at/);
});
test('later consumers retain unit startup/runtime origin instead of restarting it',()=>{
 const first=liveDeadlines(trial,authority,{wallMs:start+1000,monoUs:1000000000n,unitEnteredUs:999000000n});
 const later=liveDeadlines(trial,authority,{wallMs:start+202000,monoUs:1201000000n,unitEnteredUs:999000000n});
 assert.equal(later.local_deadline_us,first.local_deadline_us);
 assert.equal(later.live_startup_deadline_us,first.live_startup_deadline_us);
 assert(BigInt(later.live_startup_deadline_us)<1201000000n);
 assert.throws(()=>liveDeadlines(trial,authority,{wallMs:start+601000,monoUs:1600000000n,unitEnteredUs:999000000n}));
});
test('source close is attempted when finish fails, retaining both outcomes',async()=>{
 let closed=0;
 const r=await finishAndCloseSource({finish:async()=>{throw Error('fixture finish');},close:async()=>{closed++;}},true);
 assert.equal(closed,1);assert.equal(r.finish_ok,false);assert.equal(r.cleanup_ok,true);
 const failed=await finishAndCloseSource({finish:async()=>({}),close:async()=>{throw Error('fixture cleanup');}},true);
 assert.equal(failed.finish_ok,true);assert.equal(failed.cleanup_ok,false);
 const skipped=await finishAndCloseSource({finish:async()=>{throw Error('Must not finalise a stopped trial');},close:async()=>{}},false);
 assert.equal(skipped.finish_attempted,false);assert.equal(skipped.finish_ok,null);assert.equal(skipped.cleanup_ok,true);
});
test('generated preparation closure passes the actual guest digest guard',()=>{
 const closure=sourceClosure({mode:'ten-minute-qualification',subject:'fixture',expires_at:authority.expires_at,renderer_binding_sha256:'fixture',manifest:{},files:{}});
 const code=`import ast,json,sys
tree=ast.parse(open(sys.argv[1]).read())
guest=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUEST' for t in n.targets))
EXPECTED_DIGEST=sys.argv[2]
exec(guest.split('unitraw=')[0])
compile(guest,'guest','exec')
`;
 const script=new URL('./stage-native-scene-peer.py',import.meta.url).pathname;
 const run=closure=>spawnSync('/usr/bin/python3',['-B','-c',code,script,digest],{input:JSON.stringify({closure}),encoding:'utf8',timeout:5000,maxBuffer:4096});
 const good=run(closure);assert.equal(good.status,0,good.stderr);
 assert.notEqual(run({...closure,proposal_sha256:'442e3bb6d2d42ea2359d030a1710b6593b836ea84be13f9cca7b465e08cd004c'}).status,0);
});
test('missing startup invocation still stops only the exact stage-owned unit',()=>{
 const stage='/var/lib/ambient-room/diagnostics/browser-ten-minute-20261218-fixture';
 const code=ownedSourceStopCode({stage,unit:'ambient-'+stage.split('/').at(-1)+'.service',startup:{}});
 const fixture=`import sys,subprocess,pathlib,os,fcntl
from types import SimpleNamespace
from unittest.mock import patch
stopped=[]
def shown(args,**kw):
 if '-pExecStart' in args:return 'ActiveState=active\\nMainPID=1\\nInvocationID='+'a'*32+'\\nExecStart={ argv[]=/usr/bin/python3 -I -S -E -B '+sys.argv[1]+'/browser-room-peer.py ; }\\n'
 return 'ActiveState=inactive\\nMainPID=0\\nControlGroup=\\n'
def stop(args,**kw):
 assert args[:2]==['systemctl','stop'];stopped.append(args)
with patch.object(subprocess,'check_output',side_effect=shown),patch.object(subprocess,'run',side_effect=stop),patch.object(pathlib.Path,'mkdir'),patch.object(pathlib.Path,'lstat',return_value=SimpleNamespace(st_mode=0o040711,st_uid=0)),patch.object(os,'open',return_value=9999),patch.object(os,'close'),patch.object(fcntl,'flock'):exec(sys.stdin.read())
assert len(stopped)==1
`;
 const r=spawnSync('/usr/bin/python3',['-B','-c',fixture,stage],{input:code,encoding:'utf8',timeout:5000,maxBuffer:4096});assert.equal(r.status,0,r.stderr);
 assert.throws(()=>ownedSourceStopCode({stage:'/unrelated',unit:'unrelated.service'}));
});
test('shadow colour state is restored before colour drawing and diagnostic readback checks RGB',()=>{
 const lighting=readFileSync(new URL('./native-lighting.hpp',import.meta.url),'utf8');
 assert(lighting.indexOf('glDrawBuffers(1,&colorAttachment)')>lighting.indexOf('glDrawBuffers(0,nullptr)'));
 assert.match(lighting,/glReadBuffer\(colorAttachment\)/);
 const native=readFileSync(new URL('./geometry-diagnostic.cpp',import.meta.url),'utf8');
 assert.match(native,/drawBuffer==GL_COLOR_ATTACHMENT0&&readBuffer==GL_COLOR_ATTACHMENT0/);
 assert.match(native,/require\(colorWritten,"Native diagnostic colour output is black after shadow rendering"\)/);
});
test('native cube composites in linear half-float before one panorama display transform',()=>{
 const native=readFileSync(new URL('./geometry-diagnostic.cpp',import.meta.url),'utf8');
 const lighting=readFileSync(new URL('./native-lighting.hpp',import.meta.url),'utf8');
 assert.match(native,/lit\?GL_RGBA16F:GL_RGBA8/);
 assert.match(native,/std::stable_sort\(transparentDraws/);
 assert.match(native,/viewDepth\(a\)>viewDepth\(b\)/);
 assert.match(native,/glBlendFuncSeparate\(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA,GL_ONE,GL_ONE_MINUS_SRC_ALPHA\)/);
 const fragment=lighting.split('static const char* litFragment=')[1].split('static const char* nativePanoramaFragment=')[0];
 assert.doesNotMatch(fragment,/aces\(|pow\(max\(c/);
 assert.match(lighting,/if\(displayTransform\)\{vec3 c=aces\(color.rgb\)/);
});
test('published runtime code has no private host, home, route, key or actor constants',()=>{
 for(const name of ['guarded-unit.mjs','live-production-authority.mjs','native-live-sender.py',
  'scene-state.mjs','local-source-connection.mjs','stage-native-scene-peer.py',
  'prepare-native-live-trial.mjs','native-worker-client.mjs','export-scene.mjs']){
  const code=readFileSync(new URL('./'+name,import.meta.url),'utf8');
  assert.doesNotMatch(code,/\/home\/[^/\s'\"]+\/|\/data_drive\/|192\.168\.\d+\.\d+|SHA256:[A-Za-z0-9+/]{20,}|codex-thread:[0-9a-f]{8}-/);
 }
});
