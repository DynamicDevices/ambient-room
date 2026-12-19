// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Measure a coherent wall/monotonic pair; do NOT reset an existing anchor,
// retimestamp a source record, change the 1ms refusal or hide clock drift.
import assert from 'node:assert/strict';
export const nativeMonoMs=()=>Number(process.hrtime.bigint()/1000n)/1000;
export function sampleNativeClock({wallNow=Date.now,monoNow=nativeMonoMs}={}){
 // Date.now is integer milliseconds. Two unbracketed calls on opposite sides
 // of a tick can introduce a measurement error over the entire 1ms budget.
 // Accept a pair only when its monotonic sample lies within ONE wall tick.
 for(let attempt=0;attempt<4;attempt++){
  const before=wallNow(),monoMs=monoNow(),after=wallNow();
  assert(Number.isFinite(before)&&Number.isFinite(after)&&Number.isFinite(monoMs));
  assert(after>=before,'Backward wall clock while sampling');
  if(before===after)return {wallMs:before,monoMs};
 }
 throw Error('Could not measure a coherent clock pair');
}
