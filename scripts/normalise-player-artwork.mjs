// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Recover existing successful browser exports without repeating the captures.
import assert from 'node:assert/strict';
import {open,mkdtemp,writeFile} from 'node:fs/promises';
import {constants} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {neutralPlayerBase} from './player-artwork-image.mjs';
assert.equal(process.argv.length,4,'Usage: normalise-player-artwork.mjs PRIVATE_EXISTING_ARTWORK_ROOT PRIVATE_OUTPUT_PARENT');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
async function read(name){
  const handle=await open(join(process.argv[2],name),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
  try{assert.ok((await handle.stat()).isFile());return await handle.readFile();}finally{await handle.close();}
}
const manifest=JSON.parse((await read('artwork.json')).toString('utf8'));
assert.equal(manifest.kind,'ambient-room-prepared-player-artwork');assert.equal(manifest.prepared_only,true);
const source=await read('room-player-display.js'),scene=await read('room3d.bundle.js');
assert.equal(sha(source),manifest.player_source_sha256);assert.equal(sha(scene),manifest.scene_sha256);
const directory=await mkdtemp(join(process.argv[3],'player-artwork-neutral-'));
await writeFile(join(directory,'room-player-display.js'),source,{flag:'wx',mode:0o600});
await writeFile(join(directory,'room3d.bundle.js'),scene,{flag:'wx',mode:0o600});
const records=[];
for(const row of manifest.records){
  assert.equal(row.file,sha(Buffer.from(row.key))+'.png');
  const browser=await read(row.file);assert.equal(browser.length,row.bytes);assert.equal(sha(browser),row.sha256);
  const bytes=await neutralPlayerBase(browser);
  await writeFile(join(directory,row.file),bytes,{flag:'wx',mode:0o600});
  await writeFile(join(directory,'browser-'+row.file),browser,{flag:'wx',mode:0o600});
  records.push({...row,sha256:sha(bytes),bytes:bytes.length,browser_file:'browser-'+row.file,browser_sha256:sha(browser)});
}
await writeFile(join(directory,'artwork.json'),JSON.stringify({...manifest,records,
  indicator_preparation:'explicit neutral 10x6 slot at600,22; original PNG retained'}),{flag:'wx',mode:0o600});
console.log(JSON.stringify({directory,images:records.length,originals_retained:true,prepared_only:true}));
