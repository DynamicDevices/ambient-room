// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import {mkdtemp,readFile,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,basename} from 'node:path';
import {createHash} from 'node:crypto';
import test from 'node:test';
import {exportMusicLightReference} from './export-room-music-light-reference.mjs';
import {lightInteractionCases} from './room-light-fixtures.mjs';

const source=Buffer.from('Original synthetic music room capture fixture');
const expectedScene=createHash('sha256').update(source).digest('hex');
const graphics={renderer:'synthetic test fixture'};
async function fixture(t){
  const parent=await mkdtemp(join(tmpdir(),'ambient-music-reference-'));
  t.after(()=>rm(parent,{recursive:true,force:true}));
  return {source,expectedScene,expectedGraphics:graphics,parent};
}

test('one pose changes only monitor content and resumes an exact prefix',async t=>{
  const options=await fixture(t);let now=0,calls=0;
  const original=lightInteractionCases('pets',0);
  const session={sceneSha256:expectedScene,graphics,capture:async(values,seconds)=>{
    const expected=original.rows[calls].values.map(row=>row.channel==='monitors.soldering'?{...row,value:'music'}:row);
    assert.deepEqual(values,expected);assert.equal(seconds,0);calls++;now=2;return Buffer.alloc(1920*1080*8,calls);
  }};
  const first=await exportMusicLightReference({...options,session,clock:()=>now,deadline:1});
  assert.equal(first.completed,1);assert.equal(first.complete,false);
  const saved=await readFile(join(first.directory,'frame-0.rgba16'));
  now=0;
  const second=await exportMusicLightReference({...options,session,resume:basename(first.directory),clock:()=>now,deadline:1});
  assert.equal(second.completed,2);assert.equal(calls,2);
  assert.deepEqual(await readFile(join(first.directory,'frame-0.rgba16')),saved);
  const manifest=JSON.parse(await readFile(join(first.directory,'capture.json')));
  assert.equal(manifest.active.find(row=>row.channel==='monitors.soldering').value,'music');
  assert.deepEqual(lightInteractionCases('pets',0),original,'Original shared fixtures must not change');
});

test('closed wardrobe changes only its context and refuses open-context resume',async t=>{
  const options=await fixture(t);let now=0,calls=0;
  const original=lightInteractionCases('pets',0);
  const session={sceneSha256:expectedScene,graphics,capture:async(values)=>{
    const expected=original.rows[calls].values.map(row=>row.channel==='monitors.soldering'?{...row,value:'music'}:
      row.channel==='wardrobe.door'?{...row,value:'closed'}:row);
    assert.deepEqual(values,expected);calls++;now=2;return Buffer.alloc(1920*1080*8,calls);
  }};
  const first=await exportMusicLightReference({...options,wardrobePose:'closed',session,clock:()=>now,deadline:1});
  assert.equal(first.completed,1);const resume=basename(first.directory);
  const manifest=JSON.parse(await readFile(join(first.directory,'capture.json')));
  assert.equal(manifest.active.find(row=>row.channel==='wardrobe.door').value,'closed');
  await assert.rejects(exportMusicLightReference({...options,wardrobePose:'open',session,resume}),/plan changed/);
  assert.equal(calls,1,'Wrong-context resume must not capture');
  now=0;
  const second=await exportMusicLightReference({...options,wardrobePose:'closed',session,resume,clock:()=>now,deadline:1});
  assert.equal(second.completed,2);assert.equal(calls,2);
});

test('changed saved bytes, context and backend cannot be resumed',async t=>{
  const options=await fixture(t);let now=0;
  const session={sceneSha256:expectedScene,graphics,capture:async()=>{now=2;return Buffer.alloc(1920*1080*8);}};
  const first=await exportMusicLightReference({...options,session,clock:()=>now,deadline:1});
  const resume=basename(first.directory);
  await assert.rejects(exportMusicLightReference({...options,session:{...session,graphics:{renderer:'changed'}},resume}));
  await assert.rejects(exportMusicLightReference({...options,source:Buffer.from('changed'),session,resume}));
  const path=join(first.directory,'capture.json'),original=await readFile(path),changed=JSON.parse(original);
  changed.rows[0].values.find(row=>row.channel==='monitors.soldering').value='printing';
  await writeFile(path,JSON.stringify(changed));
  await assert.rejects(exportMusicLightReference({...options,session,resume}));
  await writeFile(path,original);await writeFile(join(first.directory,'frame-0.rgba16'),'changed');
  await assert.rejects(exportMusicLightReference({...options,session,resume}));
});

test('conflicting orphan bytes are never overwritten',async t=>{
  const options=await fixture(t);
  const session={sceneSha256:expectedScene,graphics,capture:async()=>Buffer.alloc(1920*1080*8)};
  const first=await exportMusicLightReference({...options,session,clock:()=>2,deadline:1});
  const path=join(first.directory,'frame-0.rgba16');await writeFile(path,'orphan');
  await assert.rejects(exportMusicLightReference({...options,session,resume:basename(first.directory),clock:()=>0,deadline:1}));
  assert.equal((await readFile(path)).toString(),'orphan');
});
