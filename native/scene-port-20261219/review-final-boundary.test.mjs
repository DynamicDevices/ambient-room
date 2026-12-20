// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI only; no source connection, GPU, real authority or network calls.
import assert from 'node:assert/strict';
import test from 'node:test';
import {runCommand} from './finite-io.mjs';
import {strictUtc,requireSourceWindow} from './source-window.mjs';
import {requireRetainedProof} from './retained-proof.mjs';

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
 assert.equal(result.status,0,result.stderr.toString());assert.match(result.stderr.toString(),/Ran 3 tests/);
});
