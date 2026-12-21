// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Every sequential cleanup operation stays INSIDE the signed trial cutoff.
import budget from './live-shutdown-budget.json' with {type:'json'};
export const SOURCE_VERIFY_MS=budget.source_verify_ms;
export const SOURCE_STOP_MS=budget.source_stop_ms; // Includes the guest's nested12s stop.
export const SOURCE_FAILURE_READ_MS=budget.source_read_ms;
export const SOURCE_FINISH_MS=budget.source_finish_ms;
export const WORKER_SHOW_MS=budget.worker_show_ms;
export const WORKER_STOP_MS=budget.worker_stop_ms;
export const CLEANUP_REAP_MARGIN_MS=budget.reap_margin_ms;
export function liveShutdownReserveMs(stopSeconds){
 if(stopSeconds!==10)throw Error('Unsupported signed stop budget');
 // Once source_complete has been accepted, close does not read failure.json.
 // Before source_complete, finish cannot reach its verification/two reads.
 const totals=['success','failure'].map(path=>budget[path].reduce((sum,key)=>{
  if(!Number.isSafeInteger(budget[key])||budget[key]<=0)throw Error('Invalid finalisation operation');return sum+budget[key];
 },0));
 const reserve=Math.max(...totals);
 if(budget.schema!==1||!Number.isSafeInteger(reserve)||reserve>150000)throw Error('Invalid finalisation budget');
 return reserve;
}
export function liveWorkWindowMs(cutoffMonoMs,nowMonoMs,stopSeconds){
 const remaining=cutoffMonoMs-nowMonoMs,reserve=liveShutdownReserveMs(stopSeconds);
 if(!Number.isFinite(remaining)||remaining<=reserve)throw Error('Insufficient signed lifetime for launch and complete shutdown');
 return remaining-reserve;
}
