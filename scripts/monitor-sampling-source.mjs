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

async function regularBytes(path,limit){
  const file=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW);
  try{
    const stat=await file.stat();assert.ok(stat.isFile()&&stat.size<=limit,'Bounded regular frozen scene/notices required');
    const bytes=await file.readFile();assert.equal(bytes.length,stat.size);return bytes;
  }finally{await file.close();}
}

export async function frozenSamplingSource(path){
  assert.ok(isAbsolute(path),'Frozen scene bundle must be an absolute path');
  // Match the existing offline scene-source bound; do not rebuild or rewrite.
  const contents=await regularBytes(path,16*1024*1024);
  const files=[{path:'room3d.bundle.js',contents}];
  if(contents.includes(Buffer.from('room3d.bundle.js.LEGAL.txt'))){
    files.push({path:'room3d.bundle.js.LEGAL.txt',contents:await regularBytes(path+'.LEGAL.txt',1024*1024)});
  }
  return files;
}
