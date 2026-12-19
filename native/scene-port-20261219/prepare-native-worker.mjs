// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Freeze one native worker closure. No launch, source activation or network.
import assert from 'node:assert/strict';
import {readFile,writeFile,readdir} from 'node:fs/promises';
import {verify,sha} from './guarded-unit.mjs';
export async function prepareNativeWorker({out,mode,synthetic}){
 const grant=await verify(),port=import.meta.dirname,root=grant.resources.private_evidence,work=grant.resources.native_renderer.source_worktree;
 const prior=root+'/native-live-packet-proof-KBvGse',proof=JSON.parse(await readFile(prior+'/result.json'));
 assert(proof.complete&&proof.build.cleanup_accepted&&proof.native.cleanup_accepted&&proof.decode.cleanup_accepted);
 const sources={...proof.sources};
 for(const [path,hash]of Object.entries(proof.sources))if(/\.(cpp|hpp|h|so(?:\.[0-9.]+)?)$/.test(path))assert.equal(sha(await readFile(path)),hash,path);
 for(const name of (await readdir(port)).filter(n=>n.endsWith('.mjs')||n==='stage-native-scene-peer.py'))sources[port+'/'+name]=sha(await readFile(port+'/'+name));
 for(const path of [work+'/scripts/browser-room-transport.mjs',work+'/public/room-contract.js',work+'/public/room-player-display.js',root+'/four-reply-inbox-20261218.mjs',root+'/four-frame-batch-window-20261218.mjs'])sources[path]=sha(await readFile(path));
 const config={output:out,mode,synthetic,binary:prior+'/geometry-diagnostic',build:proof.build,sources};
 await writeFile(out+'/worker-config.json',JSON.stringify(config,null,2)+'\n',{flag:'wx',mode:0o600});return config;
}
