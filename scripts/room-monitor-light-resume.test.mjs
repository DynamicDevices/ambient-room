// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {mkdtemp,mkdir,writeFile,readFile,symlink,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {monitorProjectionPartition} from './monitor-projection-partition.mjs';
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');

async function fixture(t){
  const parent=await mkdtemp(join(tmpdir(),'ambient-monitor-resume-test-'));
  t.after(()=>rm(parent,{recursive:true}));
  const source=join(parent,'source'),root=join(parent,'monitor-light-response-SAFE00');
  await mkdir(source);await mkdir(root);
  const bundle=Buffer.from('// synthetic source, never executed'),playerSource=Buffer.from('// synthetic player');
  const rgba=Buffer.alloc(640*360*4,255);
  for(const directory of [source,root])for(const [name,bytes] of [
    ['room3d.bundle.js',bundle],['room-player-display.js',playerSource],['player-original.rgba8',rgba]]){
    await writeFile(join(directory,name),bytes,{flag:'wx',mode:0o600});
  }
  const manifest={kind:'ambient-room-monitor-sampling-experiment',synthetic_fixture:true,complete:true,
    artwork_origin:'original-source-prepared-bytes',mip_mode:'canonical',scene_sha256:sha(bundle),
    player_source_sha256:sha(playerSource),seconds:0,values:[],records:[{kind:'player',
      original_rgba_file:'player-original.rgba8',original_rgba_sha256:sha(rgba)}]};
  await writeFile(join(source,'sampling.json'),JSON.stringify(manifest));
  const run=(...options)=>spawnSync(process.execPath,[new URL('./export-room-monitor-light-response.mjs',import.meta.url).pathname,
    source,parent,root,...options],{encoding:'utf8',timeout:5000,maxBuffer:4096});
  return {parent,source,root,run,manifest};
}

// A committed pre-browser journal: every referenced file exists with its exact
// digest, including the original/corrected projection provenance chain. These
// tests exercise journal integrity, not the numerical validity of cube pixels.
async function committedJournal(f){
  const save=async(file,bytes)=>{
    await writeFile(join(f.root,file),bytes);
    return {file,bytes:bytes.length,sha256:sha(bytes)};
  };
  const reference=await save('uv.rgba16',Buffer.from('abc'));
  const original=Buffer.from(new Float32Array(48*74*4).fill(.25).buffer);
  const originalRecord=await save('projection-original.weights32',original);
  const {bytes:corrected,method}=monitorProjectionPartition(original);
  const projection=await save('projection.weights32',corrected);
  const projectionOrigin=await save('projection-origin.json',Buffer.from(JSON.stringify({
    method,original:originalRecord,corrected_sha256:sha(corrected),
    scene_sha256:f.manifest.scene_sha256,capture_sha256:f.manifest.scene_sha256,seconds:0,
  })));
  const partial={kind:'ambient-room-monitor-light-response-capture',scene_sha256:f.manifest.scene_sha256,
    seconds:0,values:f.manifest.values,uv:reference,lod:reference,projection,
    projection_origin:projectionOrigin,transfer:reference,
    rows:[{id:'base',mask:0,color:'#000000',basis:true,black:reference,white:reference}]};
  await writeFile(join(f.root,'capture.partial.json'),JSON.stringify(partial));
  return partial;
}

test('completed captures are rejected before another browser launch',async t=>{
  const f=await fixture(t),bytes=Buffer.from('{"complete":true}');
  await writeFile(join(f.root,'capture.json'),bytes);
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/Capture already has a final manifest/);
  assert.deepEqual(await readFile(join(f.root,'capture.json')),bytes);
});

test('a different frozen source cannot be relabelled as a resume',async t=>{
  const f=await fixture(t);await writeFile(join(f.root,'room3d.bundle.js'),'different source');
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/AssertionError/);
});

test('a partial journal symlink is refused before capture',async t=>{
  const f=await fixture(t),outside=join(f.parent,'unrelated.json');
  await writeFile(outside,'{}');await symlink(outside,join(f.root,'capture.partial.json'));
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/ELOOP/);
  assert.equal(await readFile(outside,'utf8'),'{}');
});

test('resume cannot mix different animation phases',async t=>{
  const f=await fixture(t);
  await writeFile(join(f.root,'capture.partial.json'),JSON.stringify({
    kind:'ambient-room-monitor-light-response-capture',scene_sha256:f.manifest.scene_sha256,
    seconds:0,values:f.manifest.values}));
  const result=f.run('--phase-index','120');
  assert.equal(result.status,1);assert.match(result.stderr,/Resumed monitor phase changed/);
});

test('invalid phase arguments reject before reading or launching a browser',()=>{
  for(const phase of ['-1','320','1.5','01','NaN','Infinity']){
    const result=spawnSync(process.execPath,[new URL('./export-room-monitor-light-response.mjs',import.meta.url).pathname,
      '/nonexistent','/nonexistent','--phase-index',phase],{encoding:'utf8',timeout:5000,maxBuffer:4096});
    assert.equal(result.status,1);assert.doesNotMatch(result.stderr,/ENOENT/);
    assert.match(result.stderr,/phase|Phase/);
  }
});

test('resume requires a committed phase journal even before the first case',async t=>{
  const f=await fixture(t),result=f.run();
  assert.equal(result.status,1);assert.match(result.stderr,/ENOENT/);
  assert.doesNotMatch(result.stdout,/capture-ready/);
});

test('changed committed payload is refused rather than silently rehashed',async t=>{
  const f=await fixture(t),partial=await committedJournal(f);
  await writeFile(join(f.root,partial.uv.file),'xyz');
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/Committed capture payload changed/);
  assert.doesNotMatch(result.stdout,/capture-ready/);
});

test('a missing committed projection-origin reference is refused before capture',async t=>{
  const f=await fixture(t),partial=await committedJournal(f);
  delete partial.projection_origin;
  await writeFile(join(f.root,'capture.partial.json'),JSON.stringify(partial));
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/AssertionError/);
  assert.doesNotMatch(result.stdout,/capture-ready/);
});

test('a missing committed projection-origin file is refused before capture',async t=>{
  const f=await fixture(t),partial=await committedJournal(f);
  await rm(join(f.root,partial.projection_origin.file));
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/ENOENT/);
  assert.doesNotMatch(result.stdout,/capture-ready/);
});

test('a changed committed projection-origin file is refused rather than rehashed',async t=>{
  const f=await fixture(t),partial=await committedJournal(f);
  const file=join(f.root,partial.projection_origin.file),bytes=await readFile(file);
  bytes[0]^=1;await writeFile(file,bytes);
  const result=f.run();assert.equal(result.status,1);assert.match(result.stderr,/Committed capture payload changed/);
  assert.doesNotMatch(result.stdout,/capture-ready/);
});
