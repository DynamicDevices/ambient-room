// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Select signed private authority; this file never grants execution rights.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {userInfo} from 'node:os';
import {join} from 'node:path';
import {requireContainedPath} from './contained-path.mjs';
export const runtimeProfilePath=join(userInfo().homedir,'.config/ambient-room/runtime.json');
export const proposalDirectory=join(userInfo().homedir,'.cursor/config/action-proposals')+'/';
export const authorityVerifier=join(userInfo().homedir,'.agents/skills/ops-security/scripts/action-approval-gui');
let profile={};
try{const bytes=readFileSync(runtimeProfilePath);assert(bytes.length<=16384);profile=JSON.parse(bytes);}
catch(error){if(error.code!=='ENOENT')throw error;}
// Importing pure helpers in portable CI needs no private runtime selection.
// Every consequential caller still requires the live signature and bindings.
export const developmentProposal=profile.development_proposal??'';
export const developmentDigest=profile.development_digest??'';
export const executionSubject=profile.execution_subject??'';
export function requireRuntimeSelection(){
 requireContainedPath(developmentProposal,proposalDirectory);assert(/^[a-f0-9]{64}$/.test(developmentDigest));
 assert(/^codex-thread:[a-f0-9-]+$/.test(executionSubject));
}
