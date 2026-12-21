// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import test from 'node:test';
import {mkdtemp,readFile,writeFile,symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {configurePythonCiEnvironment,PYTHON_CI_ENVIRONMENT} from './python-ci-environment.mjs';
test('hosted Python step receives equivalent pre-interpreter cache protections',async()=>{
 const root=await mkdtemp(join(tmpdir(),'ambient-python-ci-')),path=join(root,'env');await writeFile(path,'EXISTING=value\n',{mode:0o600});
 assert.equal(await configurePythonCiEnvironment({}),false);
 assert.equal(await configurePythonCiEnvironment({GITHUB_ACTIONS:'true',GITHUB_ENV:path}),true);
 assert.equal(await readFile(path,'utf8'),'EXISTING=value\nPYTHONDONTWRITEBYTECODE=1\nPYTHONPYCACHEPREFIX=/proc/ambient-room-no-bytecode\n');
 const env={...process.env,...PYTHON_CI_ENVIRONMENT};delete env.PYTHONOPTIMIZE;
 const r=spawnSync('python3',['-c',"import sys;assert sys.dont_write_bytecode;assert sys.pycache_prefix=='/proc/ambient-room-no-bytecode';print('isolated-cache')"],{env,encoding:'utf8',timeout:5000});assert.equal(r.status,0,r.stderr);assert.match(r.stdout,/isolated-cache/);
 await assert.rejects(configurePythonCiEnvironment({GITHUB_ACTIONS:'true'}));
 const alias=join(root,'alias');await symlink(path,alias);await assert.rejects(configurePythonCiEnvironment({GITHUB_ACTIONS:'true',GITHUB_ENV:alias}));
 const source=await readFile(new URL('../native/scene-port-20261219/ci-adapter-units.test.mjs',import.meta.url),'utf8');assert.match(source,/await configurePythonCiEnvironment\(\)/);
});
