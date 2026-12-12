// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,basename} from 'node:path';
import {createHash} from 'node:crypto';
import {exportMusicLightReference} from '../scripts/export-room-music-light-reference.mjs';

const source=Buffer.from('Original explicit phase fixture');
const expectedScene=createHash('sha256').update(source).digest('hex');
const graphics={renderer:'synthetic test fixture'};

test('music light export forwards and binds an explicit phase through resume',async t=>{
  const parent=await mkdtemp(join(tmpdir(),'ambient-music-phase-'));
  t.after(()=>rm(parent,{recursive:true,force:true}));
  let now=0,calls=0;
  const session={sceneSha256:expectedScene,graphics,capture:async(values,seconds)=>{
    assert.equal(seconds,4);assert.equal(values.find(row=>row.channel==='monitors.soldering').value,'music');
    calls++;now=2;return Buffer.alloc(1920*1080*8);
  }};
  const options={source,expectedScene,expectedGraphics:graphics,parent,session,seconds:4,clock:()=>now,deadline:1};
  const first=await exportMusicLightReference(options);
  assert.equal(first.seconds,4);assert.equal(first.completed,1);
  const resume=basename(first.directory);
  const saved=await readFile(join(first.directory,'capture.json'));
  assert.equal(JSON.parse(saved).seconds,4);
  await assert.rejects(exportMusicLightReference({...options,resume,seconds:0}));
  assert.equal(calls,1);
  assert.ok((await readFile(join(first.directory,'capture.json'))).equals(saved));
  now=0;
  const second=await exportMusicLightReference({...options,resume});
  assert.equal(second.seconds,4);assert.equal(second.completed,2);assert.equal(calls,2);
});

test('music light export rejects invalid animation times before capture',async t=>{
  const parent=await mkdtemp(join(tmpdir(),'ambient-music-phase-'));
  t.after(()=>rm(parent,{recursive:true,force:true}));
  let calls=0;
  const session={sceneSha256:expectedScene,graphics,capture:async()=>{calls++;}};
  for(const seconds of [-1,16,NaN,Infinity,true,'4']){
    await assert.rejects(exportMusicLightReference({source,expectedScene,expectedGraphics:graphics,parent,session,seconds}));
  }
  assert.equal(calls,0);
});
