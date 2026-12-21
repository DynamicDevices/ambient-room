// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
export const LIVE_INTERPRETER_UNSET='NODE_OPTIONS NODE_PATH';
export function requireAddressFamilies(actual,expected){
 assert.equal(typeof actual,'string');assert.equal(typeof expected,'string');
 assert(actual.trim()&&expected.trim(),'Explicit address families required');
 assert.deepEqual(new Set(actual.trim().split(/\s+/)),new Set(expected.trim().split(/\s+/)),'RestrictAddressFamilies');
}
export function requireCleanLiveEnvironment(properties){
 assert.equal(properties.UnsetEnvironment,LIVE_INTERPRETER_UNSET,'Signed unit must clear Node interpreter controls');
}
export function requireUnusedLiveUnit(state){
 assert.equal(state.LoadState,'not-found','Production unit name already exists');
 assert.equal(state.ActiveState,'inactive');assert.equal(state.MainPID,'0');
 assert.equal(state.ControlGroup,'');assert.equal(state.InvocationID,'');
}
export function requireRunningLiveUnit(state,unit,{insideUnit=false,cgroup=null,invocation=null}={}){
 for(const [key,value]of Object.entries(unit.properties)){
  if(key==='RestrictAddressFamilies')requireAddressFamilies(state[key],value);
  else assert.equal(state[key],value,key);
 }
 assert.equal(state.ActiveState,'active');assert.equal(state.SubState,'running');
 assert(/^[a-f0-9]{32}$/.test(state.InvocationID));
 assert(state.ControlGroup?.endsWith('/'+unit.name));
 assert(Number.isSafeInteger(Number(state.MainPID))&&Number(state.MainPID)>0);
 if(insideUnit)assert(cgroup?.split('\n').includes('0::'+state.ControlGroup),'Worker must be inside signed unit');
 else {assert(/^[a-f0-9]{32}$/.test(invocation??''));assert.equal(state.InvocationID,invocation,'Worker invocation changed');}
}
