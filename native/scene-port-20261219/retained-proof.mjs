// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {rendererBuildBinding} from './renderer-build-binding.mjs';
export function requireRetainedProof(proof){
 assert(proof?.complete===true&&proof.schema===1,'Completed retained proof required');
 for(const name of ['build','native','decode']){
  const receipt=proof[name];assert(receipt?.complete===true&&receipt.cleanup_accepted===true,'Successful '+name+' receipt required');
  assert(typeof receipt.tool==='string'&&receipt.tool.startsWith('/')&&/^[a-f0-9]{64}$/.test(receipt.tool_sha256??''),'Exact '+name+' tool required');
  assert(Array.isArray(receipt.args)&&receipt.args.every(x=>typeof x==='string'));
 }
 assert(proof.sources&&Object.keys(proof.sources).length>0);
 for(const [path,hash]of Object.entries(proof.sources))assert(path.startsWith('/')&&/^[a-f0-9]{64}$/.test(hash));
 const binary=proof.native.tool;
 const binding=rendererBuildBinding({build:proof.build,binary});
 assert.equal(proof.native.tool_sha256,binding.binary.sha256,'Native receipt must identify built executable');
 if(proof.sources[binary]!==undefined)assert.equal(proof.sources[binary],binding.binary.sha256,'Retained executable binding mismatch');
 return proof;
}
