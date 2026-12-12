// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import {mkdir,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {createHash} from 'node:crypto';
import {renderSoundtrackWav} from '../soundtrack.mjs';
import {renderChristmasSoundtrackWav} from '../soundtrack-christmas.mjs';

if(process.argv.length!==3)throw new Error('Provide one new private audio directory');
const root=resolve(process.argv[2]);
await mkdir(root,{mode:0o700});
const files={};
for(const [name,render] of [['everyday.wav',renderSoundtrackWav],['christmas.wav',renderChristmasSoundtrackWav]]){
  const bytes=render();await writeFile(join(root,name),bytes,{flag:'wx',mode:0o600});
  files[name]={bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')};
}
await writeFile(join(root,'original-scores.json'),JSON.stringify({files,rights:'Original procedural compositions; GPL-3.0-or-later',
  attribution:'Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/',liveDeployment:false},null,2),{flag:'wx',mode:0o600});
console.log(JSON.stringify({directory:root,files,liveDeployment:false}));
