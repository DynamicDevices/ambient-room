// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {liveShutdownReserveMs} from './live-shutdown-budget.mjs';
export function strictUtc(value){
 assert(typeof value==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(value),'Explicit absolute UTC required');
 const ms=Date.parse(value);assert(Number.isFinite(ms)&&new Date(ms).toISOString()===value.replace(/Z$/,value.includes('.')?'Z':'.000Z'),'Valid UTC calendar time required');return ms;
}
export function requireSourceWindow(window,{cutoffUtc=null,stopSeconds=10,now=Date.now()}={}){
 const expiry=strictUtc(window.expires_at),restore=strictUtc(window.restore_start_at);
 assert(Number.isFinite(now)&&restore<=expiry&&now<restore,'Source window expired or restoration started');
 if(cutoffUtc!==null)assert(strictUtc(cutoffUtc)+liveShutdownReserveMs(stopSeconds)<restore,'Source restoration must follow trial cutoff and cleanup reserve');
 return {usable_until:window.restore_start_at,expires_at:window.expires_at};
}
