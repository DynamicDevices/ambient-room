// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {resolve,join} from 'node:path';

const directory=resolve(process.argv[2]||'artifacts/tall-lamp-v1');
await mkdir(directory); // Never overwrite a previously reviewed capture set.
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const sources={};
for(const file of ['public/room3d.js','public/room3d.bundle.js','public/room3d.html','public/room3d.css',
  'public/room-panorama.js','public/room-layout.js','public/room-workshop.js','public/room-state.js',
  'public/room-panda.js','public/room-capture.js','scripts/render-panorama.mjs','scripts/capture-cdp.mjs'])sources[file]=sha(await readFile(file));
const assets={};
for(const state of ['on','off','unknown','unavailable']){
  const file='lamp-'+state+'.png',output=join(directory,file);
  const child=spawn(process.execPath,['scripts/render-panorama.mjs',output],{
    env:{...process.env,ROOM_CAPTURE_LAMP:state,ROOM_CAPTURE_QUALITY:'full',ROOM_CAPTURE_PANDA:'unknown'},stdio:'inherit'});
  const [code]=await once(child,'exit');
  if(code!==0)throw new Error('Lamp capture failed: '+state);
  assets[file]=sha(await readFile(output));
}
// Reject a source edit midway through capture; all states must share geometry.
for(const [file,hash] of Object.entries(sources))if(sha(await readFile(file))!==hash)throw new Error('Scene changed during capture');
const manifest={schema:1,width:2560,height:1440,projection:'equirectangular',
  capturePosition:[.45,1.32,.45],faceSize:1024,exposure:1.05,ceiling:'off',shadows:true,sources,assets,
  attribution:'h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk',license:'GPL-3.0-or-later'};
await writeFile(join(directory,'manifest.json'),JSON.stringify(manifest,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({manifest:join(directory,'manifest.json'),states:Object.keys(assets).length}));
