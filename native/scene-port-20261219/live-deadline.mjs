// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
// Invoke only after exact production authority verification. Prepared input
// timestamps are deliberately irrelevant. An existing unit's origin never moves.
export function liveDeadlines(trial,authority,{wallMs=Date.now(),monoUs=process.hrtime.bigint()/1000n,unitEnteredUs=null}={}){
 const start=Date.parse(trial.start_not_before_utc),cutoff=Date.parse(trial.cutoff_utc),expiry=Date.parse(authority.expires_at);
 assert(Number.isFinite(start)&&Number.isFinite(cutoff)&&Number.isFinite(expiry));
 assert(start<=wallMs&&wallMs<cutoff&&cutoff<=expiry&&cutoff-start<=600000);
 assert(Number.isSafeInteger(trial.unit.runtime_seconds)&&trial.unit.runtime_seconds>0&&trial.unit.stop_seconds===10);
 assert(trial.unit.runtime_seconds+trial.unit.stop_seconds<=600);
 const cutoffUs=monoUs+BigInt(Math.floor((cutoff-wallMs)*1000));
 let deadlineUs=cutoffUs,startupUs=cutoffUs;
 if(unitEnteredUs!==null){
  assert(typeof unitEnteredUs==='bigint'&&unitEnteredUs>0n&&unitEnteredUs<=monoUs);
  const runtimeUs=unitEnteredUs+BigInt(trial.unit.runtime_seconds)*1000000n;
  // This hard deadline comes from systemd, including time already consumed.
  deadlineUs=runtimeUs<cutoffUs?runtimeUs:cutoffUs;
  startupUs=unitEnteredUs+150000000n;if(startupUs>deadlineUs)startupUs=deadlineUs;
  assert(monoUs<deadlineUs,'Production unit runtime expired');
 }
 return {local_deadline_us:String(deadlineUs),live_startup_deadline_us:String(startupUs),expires_at:authority.expires_at,cutoffMonoMs:Number(cutoffUs)/1000};
}
