// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// One full-room music pose, not a motion cycle or production admission.
import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile,rename,lstat,open} from 'node:fs/promises';
import {constants} from 'node:fs';
import {join,isAbsolute} from 'node:path';
import {createHash,randomUUID} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {lightInteractionCases} from './room-light-fixtures.mjs';
import {withWardrobeFixture} from './room-wardrobe-fixture.mjs';

const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const size=1920*1080*4*2,stripBytes=32*1920*4*2;
const hashes=bytes=>Array.from({length:34},(_,index)=>sha(bytes.subarray(index*stripBytes,(index+1)*stripBytes)));

async function bound(path,limit){
  const file=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
  try{
    const info=await file.stat();assert.ok(info.isFile()&&info.size<=limit);
    const data=await file.readFile();assert.equal(data.length,info.size);return data;
  }finally{await file.close();}
}

export async function exportMusicLightReference({source,expectedScene,expectedGraphics,parent,resume,
    session,seconds=0,wardrobePose=null,clock=Date.now,deadline=clock()+150000,onCheckpoint=async()=>{}}){
  assert.ok(Buffer.isBuffer(source)&&source.length>0&&source.length<=16*1024*1024);
  assert.match(expectedScene,/^[0-9a-f]{64}$/);assert.equal(sha(source),expectedScene);
  assert.ok(expectedGraphics&&typeof expectedGraphics==='object'&&!Array.isArray(expectedGraphics));
  assert.ok(isAbsolute(parent)&&!(await lstat(parent)).isSymbolicLink()&&(await lstat(parent)).isDirectory());
  assert.ok(resume===undefined||/^joint-light-music-[A-Za-z0-9]+$/.test(resume));
  assert.ok(typeof clock==='function'&&Number.isFinite(deadline)&&typeof onCheckpoint==='function');
  const bytes=Buffer.from(source),graphics=structuredClone(expectedGraphics);
  const original=lightInteractionCases('pets',seconds);
  const music=values=>withWardrobeFixture(values.map(row=>row.channel==='monitors.soldering'?{...row,value:'music'}:{...row}),wardrobePose);
  const design={...original,active:music(original.active),rows:original.rows.map(row=>({...row,values:music(row.values)}))};
  const directory=resume?join(parent,resume):await mkdtemp(join(parent,'joint-light-music-'));
  assert.ok(!(await lstat(directory)).isSymbolicLink());
  const work=async({capture,sceneSha256,graphics:actualGraphics})=>{
    assert.equal(sceneSha256,expectedScene);assert.deepEqual(actualGraphics,graphics,'Exact graphics backend required');
    const header={schema:1,kind:'ambient-room-joint-light-proof',synthetic_fixture:true,complete:false,
      case:'pets',scene_sha256:sceneSha256,graphics:actualGraphics,width:1920,height:1080,
      exposure:1.05,strip_rows:32,...design,completed:[]};
    let manifest=header;
    if(resume){
      manifest=JSON.parse(await bound(join(directory,'capture.json'),1024*1024));
      assert.deepEqual({...manifest,complete:false,completed:[]},header,'Source/room/backend/plan changed');
      assert.ok(typeof manifest.complete==='boolean'&&Array.isArray(manifest.completed)&&manifest.completed.length<=40);
      for(const [index,row]of manifest.completed.entries()){
        assert.deepEqual(Object.keys(row).sort(),['file','index','sha256','strips']);
        assert.equal(row.index,index);assert.equal(row.file,`frame-${index}.rgba16`);
        const saved=await bound(join(directory,row.file),size);assert.equal(saved.length,size);
        assert.equal(sha(saved),row.sha256);assert.deepEqual(hashes(saved),row.strips);
      }
      if(manifest.complete)assert.equal(manifest.completed.length,40);
    }
    const checkpoint=async()=>{
      const payload=Buffer.from(JSON.stringify(manifest));
      const temporary=join(directory,`progress-${randomUUID()}.json`);
      await writeFile(temporary,payload,{flag:'wx',mode:0o600});await rename(temporary,join(directory,'capture.json'));
      await onCheckpoint({directory,completed:manifest.completed.length,frames:40,
        complete:manifest.complete,scene_sha256:sceneSha256,capture_sha256:sha(payload)});
    };
    if(!manifest.complete){
      await checkpoint();
      for(let index=manifest.completed.length;index<design.rows.length;index++){
        if(clock()>deadline)break;
        const captured=await capture(design.rows[index].values,design.seconds);
        assert.ok(Buffer.isBuffer(captured));assert.equal(captured.length,size);
        const file=`frame-${index}.rgba16`,path=join(directory,file);
        try{await writeFile(path,captured,{flag:'wx',mode:0o600});}
        catch(error){
          if(error.code!=='EEXIST')throw error;
          // A binary deep-equality failure can construct an enormous diff.
          // Compare exact bytes without formatting the captured16MB payload.
          assert.ok((await bound(path,size)).equals(captured),'Orphan frame differs');
        }
        manifest.completed.push({index,file,sha256:sha(captured),strips:hashes(captured)});
        await checkpoint();
      }
      manifest.complete=manifest.completed.length===40;await checkpoint();
    }
    return {directory,complete:manifest.complete,completed:manifest.completed.length,frames:40,seconds:design.seconds,
      synthetic_fixture:true,continuous_cycle_qualified:false,live_acceptance:false};
  };
  return session?work(session):withOfflineRoomCapture(work,{sceneBundle:bytes});
}
