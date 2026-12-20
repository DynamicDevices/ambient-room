// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Freeze one native worker closure; rebuild changed native source offline.
// No renderer, source activation, qualification or network launch.
import assert from 'node:assert/strict';
import {readFile,writeFile,readdir} from 'node:fs/promises';
import {dirname,resolve} from 'node:path';
import {verify,sha,guardedUnit} from './guarded-unit.mjs';
import {freezeSceneInputs} from './scene-inputs.mjs';
import {runtimeProfilePath,executionSubject} from './runtime-selection.mjs';
import {requireContainedPath} from './contained-path.mjs';
import {requireRetainedProof} from './retained-proof.mjs';
export const WORKTREE_INPUTS=Object.freeze(['package.json','scripts/browser-room-transport.mjs','public/room-contract.js','public/room-state.js','public/room-player-display.js']);
export function retainedWorkerSources(priorSources,root){
 const sources={...priorSources};
 // Historical proof keeps its original bytes. These retired helpers are not
 // runtime dependencies; do not carry their private paths into a new closure.
 for(const name of ['four-reply-inbox-20261218.mjs','four-frame-batch-window-20261218.mjs'])delete sources[root+'/'+name];
 return sources;
}
export async function bindWorkerWorktree(sources,work){
 for(const name of WORKTREE_INPUTS){const path=work+'/'+name;sources[path]=sha(await readFile(path));}
}
export async function prepareNativeWorker({out,mode,synthetic,priorProofPath}){
 const grant=await verify(),port=import.meta.dirname,root=grant.resources.private_evidence,work=grant.resources.native_renderer.source_worktree;
 assert(typeof priorProofPath==='string'&&resolve(priorProofPath)===priorProofPath&&priorProofPath.startsWith(root+'/')&&priorProofPath.endsWith('/result.json'),'Supply priorProofPath: the retained completed native packet proof result.json under the signed private evidence directory; see LIVE-PREPARATION.md');
 requireContainedPath(priorProofPath,root,{nested:true});
 const prior=dirname(priorProofPath),raw=await readFile(priorProofPath).catch(()=>{throw Error('Required priorProofPath is unavailable; supply a retained completed native packet proof, never launch a replacement test');}),proof=JSON.parse(raw);
 requireRetainedProof(proof);
 const sources=retainedWorkerSources(proof.sources,root);
 sources[priorProofPath]=sha(raw);
 Object.assign(sources,await freezeSceneInputs(grant.resources.renderer_assets.archive));
 sources[runtimeProfilePath]=sha(await readFile(runtimeProfilePath));
 let nativeChanged=false;
 for(const [path,hash]of Object.entries(proof.sources))if(/\.(cpp|hpp|h|so(?:\.[0-9.]+)?)$/.test(path)){
  const actual=sha(await readFile(path));
  if(path.startsWith(port+'/')&&/\.(cpp|hpp|h)$/.test(path)){nativeChanged||=actual!==hash;sources[path]=actual;}
  else assert.equal(actual,hash,path);
 }
 // Enumerate the present source set, not just files known to an old proof.
 // A newly included header must both invalidate the binary and be signed.
 for(const name of (await readdir(port,{recursive:true})).filter(n=>/\.(cpp|hpp|h|mjs)$/.test(n)||n==='live-shutdown-budget.json'||n==='stage-native-scene-peer.py')){
  const path=port+'/'+name,actual=sha(await readFile(path));
  if(/\.(cpp|hpp|h)$/.test(name))nativeChanged||=actual!==proof.sources[path];
  sources[path]=actual;
 }
 await bindWorkerWorktree(sources,work);
 let binary=prior+'/geometry-diagnostic',build=proof.build;
 if(nativeChanged){
  // Necessary offline compilation, not a renderer/qualification launch. Old
  // runtime proof cannot establish the behaviour of this rebuilt candidate.
  binary=out+'/geometry-diagnostic';
  build=await guardedUnit({out,name:'live-source-build',tool:'/usr/bin/c++',args:['-std=c++17','-O2','-Wall','-Wextra',port+'/geometry-diagnostic.cpp','-o',binary,'-lEGL','-lGLESv2','-lavcodec','-lavutil','-lva','-lva-drm'],seconds:170});
  build.candidate_sha256=sha(await readFile(binary));build.sources={...sources};build.runtime_acceptance=false;
  for(const [path,hash]of Object.entries(sources))if(/\.(cpp|hpp|h|so(?:\.[0-9.]+)?)$/.test(path))assert.equal(sha(await readFile(path)),hash,path);
 }
 assert.equal(sha(await readFile(binary)),build.candidate_sha256,'Prepared executable must match its completed build');
 const config={output:out,mode,synthetic,binary,build,sources,execution_subject:executionSubject};
 await writeFile(out+'/worker-config.json',JSON.stringify(config,null,2)+'\n',{flag:'wx',mode:0o600});return config;
}
