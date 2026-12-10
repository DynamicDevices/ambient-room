// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Continuous browser motion and bounded offline assets share a seamless period.
export const ROOM_LOOP_SECONDS=16;
export const ROOM_LOOP_FPS=20;
export function roomLoopTime(seconds){
  if(!Number.isFinite(seconds)||seconds<0)throw new TypeError('Finite nonnegative animation time required');
  // Remove sub-nanosecond remainder noise without quantizing visible movement.
  return (Math.round((seconds%ROOM_LOOP_SECONDS)*1e9)/1e9)%ROOM_LOOP_SECONDS;
}
export function roomLoopAngle(seconds){return roomLoopTime(seconds)*2*Math.PI/ROOM_LOOP_SECONDS;}
