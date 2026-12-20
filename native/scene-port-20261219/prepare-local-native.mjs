// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {readFile,writeFile,mkdir,copyFile} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {prepareNativeWorker} from './prepare-native-worker.mjs';
import {verify,sha} from './guarded-unit.mjs';
import {rendererBuildBinding} from './renderer-build-binding.mjs';
export async function prepareLocalNative({out,mode,synthetic,priorProofPath}){
 const grant=await verify(),config=await prepareNativeWorker({out,mode,synthetic,priorProofPath}),work=grant.resources.source_worktree;
 const pyav=grant.resources.local_media_placement.installed_pyav,site=resolve(dirname(pyav.record.path),'..');
 for(const line of (await readFile(pyav.record.path,'utf8')).trim().split('\n')){
  const [name,hash]=line.split(',');const path=resolve(site,name);assert(path.startsWith(pyav.environment+'/'));
  const actual=sha(await readFile(path));
  if(hash){assert(hash.startsWith('sha256='));assert.equal(actual,Buffer.from(hash.slice(7),'base64url').toString('hex'),path);}
  config.sources[path]=actual;
 }
 config.sources[pyav.record.path]=pyav.record.sha256;config.sources[pyav.python.path]=pyav.python.sha256;
 for(const name of ['browser-room-peer.py','browser_room_transport.py','browser_qualification_media.py','room_state.py','lamp_state.py']){const path=work+'/scripts/guest/'+name;config.sources[path]=sha(await readFile(path));}
 for(const name of ['local-media-peer.py','native-live-sender.py']){const helper=import.meta.dirname+'/'+name;config.sources[helper]=sha(await readFile(helper));}
 const stage=out+'/local-media';await mkdir(stage,{mode:0o700});await mkdir(stage+'/results',{mode:0o700});
 const accepted=grant.resources.renderer_assets.accepted_audio;
 assert(accepted?.path&&/^[a-f0-9]{64}$/.test(accepted.sha256),'Signed accepted-audio resource required');
 const source=accepted.path;
 assert.equal(sha(await readFile(source)),accepted.sha256,'Signed accepted audio changed');
 await copyFile(source,stage+'/accepted.m4a');
 assert.equal(sha(await readFile(stage+'/accepted.m4a')),'d914dff4eab0b5999af96974152581fbf35e524175a3f43630939cff02a93bef');
 config.sources[stage+'/accepted.m4a']=sha(await readFile(stage+'/accepted.m4a'));
 Object.assign(config,{pyav_site:site,local_admission:true,worktree:work,media_stage:stage,expires_at:grant.authority.expires_at,local_deadline_us:String(process.hrtime.bigint()/1000n+BigInt(mode==='diagnostic'?180:780)*1000000n)});
 const manifest={schema:1,mode,synthetic,backend:'native-local-original-admission-mux',sources:config.sources,build:rendererBuildBinding(config),grant:grant.proposal_sha256};
 config.renderer_binding_sha256=sha(JSON.stringify(manifest));
 // prepareNativeWorker created the private configuration in this new exclusive
 // output; complete it before any launch, then freeze it for every phase.
 await writeFile(out+'/worker-config.json',JSON.stringify(config,null,2)+'\n',{mode:0o600});
 await writeFile(out+'/local-manifest.json',JSON.stringify(manifest,null,2)+'\n',{flag:'wx',mode:0o600});
 return config;
}
