// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
export const LIVE_INTERPRETER_UNSET='NODE_OPTIONS NODE_PATH';
export function liveCpuContract(unit){
 const percent=Object.hasOwn(unit,'cpu_quota_percent')?unit.cpu_quota_percent:100;
 assert(Number.isSafeInteger(percent)&&[100,200].includes(percent),'Exact signed CPU allowance required');
 const perSecond=(percent/100)+'s';
 assert.equal(unit.properties.CPUQuotaPerSecUSec,perSecond,'Signed CPU setting mismatch');
 return {percent,perSecond};
}
export function requireCpuMax(raw,percent){
 assert(Number.isSafeInteger(percent)&&[100,200].includes(percent));
 const fields=raw.trim().split(/\s+/);assert.equal(fields.length,2);
 assert(fields.every(x=>/^[0-9]+$/.test(x)),'Finite kernel CPU quota required');
 const [quota,period]=fields.map(Number);
 assert(Number.isSafeInteger(quota)&&Number.isSafeInteger(period)&&quota>0&&period>0);
 assert.equal(quota,period*(percent/100),'Kernel CPU quota differs from signed allowance');
}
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
