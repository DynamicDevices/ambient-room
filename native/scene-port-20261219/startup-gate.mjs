// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
// Readiness is not BEGIN. Only the completed handshake releases this original
// deadline; no transition or repeated callback can restart its clock.
export function startupGate(deadlineMonoMs,onExpired,{now=()=>Number(process.hrtime.bigint()/1000n)/1000,setTimer=setTimeout,clearTimer=clearTimeout}={}){
 assert(Number.isFinite(deadlineMonoMs)&&deadlineMonoMs>now(),'Original startup deadline exceeded');
 let expired=false,closed=false;
 const timer=setTimer(()=>{expired=true;onExpired(Error('Original startup deadline exceeded'));},Math.max(1,deadlineMonoMs-now()));
 return {
  begun(){assert(!closed&&!expired&&now()<deadlineMonoMs,'BEGIN exceeded original startup deadline');closed=true;clearTimer(timer);},
  close(){closed=true;clearTimer(timer);}
 };
}
