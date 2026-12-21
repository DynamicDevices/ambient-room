// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI: real self-contained C++ compilation/execution; no GPU or network.
import assert from 'node:assert/strict';
import test from 'node:test';
import {mkdtemp,readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
test('retained full-renderer compile receipt covers the exact current source closure',async()=>{
 const r=JSON.parse(await readFile(new URL('./renderer-build-receipt.json',import.meta.url)));
 assert.equal(r.schema,1);assert.equal(r.kind,'retained-full-renderer-host-build');assert.equal(r.complete,true);assert.equal(r.cleanup_accepted,true);
 assert.equal(r.renderer_executed,false);assert.equal(r.tests_executed,false);
 assert.equal(r.compiler.path,'/usr/bin/c++');assert.match(r.compiler.sha256,/^[a-f0-9]{64}$/);assert.match(r.binary_sha256,/^[a-f0-9]{64}$/);
 assert.match(r.retained_evidence.source_receipt_sha256,/^[a-f0-9]{64}$/);assert.match(r.retained_evidence.unit_receipt_sha256,/^[a-f0-9]{64}$/);
 assert.deepEqual(Object.keys(r.sources).sort(),['geometry-diagnostic.cpp','gpu-surface-probe.hpp','native-frustum.hpp','native-lighting.hpp','native-primitives.hpp','native-scene-profile.hpp','native-state-test.cpp','native-state.hpp'].sort());
 assert.deepEqual(r.arguments,['-std=c++17','-O2','-Wall','-Wextra','geometry-diagnostic.cpp','-o','geometry-diagnostic','-lEGL','-lGLESv2','-lavcodec','-lavutil','-lva','-lva-drm']);
 for(const[name,expected]of Object.entries(r.sources)){
  const raw=await readFile(new URL('./'+name,import.meta.url));assert.equal(createHash('sha256').update(raw).digest('hex'),expected,'Full renderer receipt stale: '+name);
  for(const match of raw.toString().matchAll(/^\s*#\s*include\s*"([^"]+)"/gm))assert(r.sources[match[1]],'Unbound renderer header: '+match[1]);
 }
});
test('native parser and frustum compile and reject invalid state',async()=>{
 const out=await mkdtemp(join(tmpdir(),'ambient-native-ci-')),binary=join(out,'native-state-test');
 const build=spawnSync('c++',['-std=c++17','-O2','-Wall','-Wextra',new URL('./native-state-test.cpp',import.meta.url).pathname,'-o',binary],{encoding:'utf8',timeout:120000,maxBuffer:16384});
 assert.equal(build.status,0,build.stderr);
 const run=spawnSync(binary,[],{input:'GONATIVE\n',encoding:'utf8',timeout:10000,maxBuffer:4096});
 assert.equal(run.status,0,run.stderr);assert.match(run.stdout,/NATIVE_STATE_TESTS_PASS count=23/);assert.match(run.stdout,/NATIVE10_STATE_TESTS_PASS count=4/);assert.match(run.stdout,/NATIVE_FRUSTUM_TESTS_PASS count=15/);assert.match(run.stdout,/NATIVE_PRIMITIVE_TESTS_PASS count=12/);assert.match(run.stdout,/NATIVE_PROJECTION_TESTS_PASS count=6/);
});
