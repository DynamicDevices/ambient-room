// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required hosted CI only. No source, GPU, sender or credential access.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile,mkdtemp,writeFile,mkdir,symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {requireContainedPath} from './contained-path.mjs';
import {ownedSourceStopCode} from './source-cleanup.mjs';
import {liveShutdownReserveMs,CLEANUP_REAP_MARGIN_MS} from './live-shutdown-budget.mjs';
import budget from './live-shutdown-budget.json' with {type:'json'};
const code=name=>readFile(new URL(name,import.meta.url),'utf8');

test('all authority entrypoints refuse optimised Python before any runtime operations',async()=>{
 const stager=await code('./stage-native-scene-peer.py');
 const snippets=[stager,...['GUEST','HOST'].map(name=>stager.split(name+"=r'''\n")[1].split("'''")[0]),
  await code('./local-media-peer.py'),await code('./native-live-sender.py'),await code('../../scripts/guest/browser-room-peer.py'),
  ownedSourceStopCode({stage:'/var/lib/ambient-room/diagnostics/browser-ten-minute-20261218-ci',unit:'ambient-browser-ten-minute-20261218-ci.service'})];
 for(const source of snippets){
  const guard=source.match(/if sys.flags.optimize:\n[ \t]+raise RuntimeError\([^\n]+\)/);
  assert(guard,'Explicit non-assert optimisation refusal required');
  // Execute just the real guard: never import or launch a media/source entrypoint.
  const prefix='import sys\n'+guard[0]+"\nassert not sys.flags.optimize\nprint('checked')\n";
  for(const args of [['-O'],[]]){
   const run=spawnSync('python3',[...args,'-c',prefix],{env:{...process.env,PYTHONOPTIMIZE:'1'},encoding:'utf8',timeout:5000});
   assert.equal(run.status,1);assert.match(run.stderr,/optimisation is forbidden/);assert(!run.stdout.includes('checked'));
  }
  const clean=spawnSync('python3',['-E','-B','-c',prefix],{env:{...process.env,PYTHONOPTIMIZE:'1'},encoding:'utf8',timeout:5000});
  assert.equal(clean.status,0,clean.stderr);assert.equal(clean.stdout.trim(),'checked');
 }
});
test('slow sequential worker and source cleanup finish inside the original cutoff',()=>{
 const cutoff=600000,reserve=liveShutdownReserveMs(10);
 // Include finish's handshake, authority verification and BOTH reads, then
 // close's separate verification/stop. Failed finish takes the other path.
 for(const path of ['success','failure']){
  let now=cutoff-reserve;
  for(const key of budget[path].filter(key=>key!=='reap_margin_ms')){
   now+=budget[key];assert(now<cutoff);
  }
  assert(now+CLEANUP_REAP_MARGIN_MS<=cutoff);
 }
 assert.equal(reserve,149000);assert(reserve<=150000);assert.throws(()=>liveShutdownReserveMs(NaN));
});
test('proposal and retained-proof paths reject traversal, sibling prefixes and symlinks',async()=>{
 const base=await mkdtemp(join(tmpdir(),'ambient-contained-ci-')),root=join(base,'proposals');await mkdir(root);
 const file=join(root,'signed.json');await writeFile(file,'{}');
 assert.equal(requireContainedPath(file,root),file);
 assert.equal(requireContainedPath(join(root,'future.json'),root,{future:true}),join(root,'future.json'));
 for(const path of [root+'-other/x.json',root+'/../outside.json'])assert.throws(()=>requireContainedPath(path,root,{future:true}));
 await symlink(file,join(root,'alias.json'));assert.throws(()=>requireContainedPath(join(root,'alias.json'),root));
 await mkdir(join(root,'nested'));await writeFile(join(root,'nested','result.json'),'{}');
 assert.equal(requireContainedPath(join(root,'nested','result.json'),root,{nested:true}),join(root,'nested','result.json'));
 await symlink(base,join(root,'escape'));assert.throws(()=>requireContainedPath(join(root,'escape','future.json'),root,{nested:true,future:true}));
});
