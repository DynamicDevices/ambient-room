// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import {constants} from 'node:fs';
import {open} from 'node:fs/promises';
import {isAbsolute,basename} from 'node:path';

export function samplingBundleBytes(files){
  const scene=files.filter(file=>basename(file.path)==='room3d.bundle.js');
  assert.equal(scene.length,1,'One exact scene bundle output required');
  return Buffer.from(scene[0].contents);
}

export async function boundedRegularBytes(path,limit,exact=null){
  assert.ok(Number.isSafeInteger(limit)&&limit>0,'Positive regular-file bound required');
  const file=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
  try{
    const stat=await file.stat();assert.ok(stat.isFile()&&stat.size<=limit&&(exact===null||stat.size===exact),'Bounded regular file required');
    const bytes=Buffer.alloc(stat.size+1),{bytesRead}=await file.read(bytes,0,bytes.length,0);
    assert.equal(bytesRead,stat.size,'Frozen source size changed during bounded read');
    return bytes.subarray(0,bytesRead);
  }finally{await file.close();}
}

export async function frozenSamplingSource(path){
  assert.ok(isAbsolute(path),'Frozen scene bundle must be an absolute path');
  // Match the existing offline scene-source bound; do not rebuild or rewrite.
  const contents=await boundedRegularBytes(path,16*1024*1024);
  const files=[{path:'room3d.bundle.js',contents}];
  if(contents.includes(Buffer.from('room3d.bundle.js.LEGAL.txt'))){
    files.push({path:'room3d.bundle.js.LEGAL.txt',contents:await boundedRegularBytes(path+'.LEGAL.txt',1024*1024)});
  }
  return files;
}
