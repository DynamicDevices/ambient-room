// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Every sequential cleanup operation stays INSIDE the signed trial cutoff.
export const SOURCE_VERIFY_MS=25000;
export const SOURCE_STOP_MS=20000; // Includes the guest's nested12s stop.
export const SOURCE_FAILURE_READ_MS=20000;
export const WORKER_SHOW_MS=5000;
export const WORKER_STOP_MS=11000;
export const CLEANUP_REAP_MARGIN_MS=3000;
export function liveShutdownReserveMs(stopSeconds){
 if(stopSeconds!==10)throw Error('Unsupported signed stop budget');
 return WORKER_STOP_MS+WORKER_SHOW_MS+SOURCE_VERIFY_MS+
  SOURCE_STOP_MS+SOURCE_FAILURE_READ_MS+CLEANUP_REAP_MARGIN_MS;
}
export function liveWorkWindowMs(cutoffMonoMs,nowMonoMs,stopSeconds){
 const remaining=cutoffMonoMs-nowMonoMs,reserve=liveShutdownReserveMs(stopSeconds);
 if(!Number.isFinite(remaining)||remaining<=reserve)throw Error('Insufficient signed lifetime for launch and complete shutdown');
 return remaining-reserve;
}
