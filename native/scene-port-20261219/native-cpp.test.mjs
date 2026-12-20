// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required CI: real self-contained C++ compilation/execution; no GPU or network.
import assert from 'node:assert/strict';
import test from 'node:test';
import {mkdtemp} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
test('native parser and frustum compile and reject invalid state',async()=>{
 const out=await mkdtemp(join(tmpdir(),'ambient-native-ci-')),binary=join(out,'native-state-test');
 const build=spawnSync('c++',['-std=c++17','-O2','-Wall','-Wextra',new URL('./native-state-test.cpp',import.meta.url).pathname,'-o',binary],{encoding:'utf8',timeout:120000,maxBuffer:16384});
 assert.equal(build.status,0,build.stderr);
 const run=spawnSync(binary,[],{input:'GONATIVE\n',encoding:'utf8',timeout:10000,maxBuffer:4096});
 assert.equal(run.status,0,run.stderr);assert.match(run.stdout,/NATIVE_STATE_TESTS_PASS count=23/);assert.match(run.stdout,/NATIVE_FRUSTUM_TESTS_PASS count=15/);assert.match(run.stdout,/NATIVE_PRIMITIVE_TESTS_PASS count=12/);assert.match(run.stdout,/NATIVE_PROJECTION_TESTS_PASS count=5/);
});
