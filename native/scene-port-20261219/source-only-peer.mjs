// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {digest,sha} from './guarded-unit.mjs';
import {executionSubject} from './runtime-selection.mjs';
export function sourceClosure({mode,subject,expires_at,renderer_binding_sha256,manifest,files}){
 return {schema:1,mode,role:'original-source-only',proposal_sha256:digest,subject,expires_at,renderer_binding_sha256,manifest,
  files:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,sha(v)]))};
}
export async function sourceOnlyPeer(original,subject=executionSubject){
 assert(/^codex-thread:[a-f0-9-]+$/.test(subject),'Explicit signed execution subject required');
 const marker='def run(stage):',footer="if __name__=='__main__':";
 assert.equal(original.split(marker).length,2);assert.equal(original.split(footer).length,2);
 const body=await readFile(import.meta.dirname+'/native-source-peer-body.py','utf8');
 const old='eb583eea32038786105da1bb2771077860da52265bf1c6c75056e690b2caf644';
 assert.equal(original.split(old).length,2);
 const oldSubject="'codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e'";
 assert.equal(original.split(oldSubject).length,2);
 return original.slice(0,original.indexOf(marker)).replace(old,digest).replace(oldSubject,JSON.stringify(subject))+body+'\n\n'+original.slice(original.indexOf(footer));
}
export function sourceOnlyTransport(original){
 const marker="    for data in [struct.pack('!II', len(raw), len(payload)),raw,payload]:";
 assert.equal(original.split(marker).length,2);
 return original.replace(marker,"    parts=[struct.pack('!II', len(raw), len(payload)),raw,payload]\n    if len(payload)<=MAX_SNAPSHOT_BYTES:parts=[b''.join(parts)]\n    for data in parts:");
}
