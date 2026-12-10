// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Prepare a deterministic, secret-free candidate; no deployment from this tool.
import {mkdir,copyFile,readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join,resolve} from 'node:path';
import {execFileSync} from 'node:child_process';

const candidatePath=process.env.AMBIENT_TWIN_CANDIDATE??'artifacts/twin-candidate-20261209';
if(!/^artifacts\/twin-[a-zA-Z0-9-]+$/.test(candidatePath))throw new Error('Named project artifact directory required');
const directory=resolve(candidatePath);
await mkdir(directory);for(const folder of ['assets','packages'])await mkdir(join(directory,folder));
const files={};
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
async function copy(source,target){await copyFile(source,join(directory,target));files[target]=sha(await readFile(source));}
for(const name of ['stream-twin.py','lamp_mqtt.py','lamp_state.py','prepare-twin-candidate.py'])await copy('scripts/guest/'+name,name);
for(const name of ['test_lamp_mqtt.py','test_lamp_state.py']){
  // The actual unit-test module path is project-relative; retain that layout.
  // These copies are evidence for inspection, not automatically executed here.
  await copy('test/'+name,name);
}
const assetDirectory=process.env.AMBIENT_LAMP_ASSETS??'artifacts/tall-lamp-v1';
if(!/^artifacts\/[a-zA-Z0-9-]+$/.test(assetDirectory))throw new Error('Named project asset directory required');
const assetManifest=JSON.parse(await readFile(assetDirectory+'/manifest.json','utf8'));
if(assetManifest.width!==2560||assetManifest.height!==1440||assetManifest.projection!=='equirectangular')throw new Error('Broadcast geometry changed');
for(const [file,expected] of Object.entries(assetManifest.assets)){
  if(sha(await readFile(assetDirectory+'/'+file))!==expected)throw new Error('Asset drift');
  await copy(assetDirectory+'/'+file,'assets/'+file);
}
await copy(assetDirectory+'/manifest.json','assets/manifest.json');
const profile=JSON.parse(await readFile('artifacts/mqtt-guest-bundle/profile.json','utf8'));
for(const pkg of profile.packages){
  if(sha(await readFile('artifacts/mqtt-guest-bundle/'+pkg.file))!==pkg.sha256)throw new Error('Package drift');
  await copy('artifacts/mqtt-guest-bundle/'+pkg.file,'packages/'+pkg.file);
}
await copy('artifacts/mqtt-guest-bundle/profile.json','packages/profile.json');
const manifest={schema:1,files,original_media_sha256:sha(await readFile('artifacts/ambient-360-trial.mp4'))};
await writeFile(join(directory,'candidate.json'),JSON.stringify(manifest,null,2)+'\n',{flag:'wx'});
const archive=directory+'.tar';
execFileSync('tar',['-cf',archive,'-C',directory,...Object.keys(files),'candidate.json']);
console.log(JSON.stringify({archive,candidate_sha256:sha(await readFile(join(directory,'candidate.json'))),archive_sha256:sha(await readFile(archive))}));
