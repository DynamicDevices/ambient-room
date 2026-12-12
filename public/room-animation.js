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

// One smooth, quiet gesture within the shared seamless loop. No random events,
// presence inference, accumulating counters or motion while the pet is absent.
export function roomLoopPulse(seconds,start,duration){
  if(!Number.isFinite(start)||!Number.isFinite(duration)||start<0||duration<=0||start+duration>ROOM_LOOP_SECONDS)throw new TypeError('Gesture must fit inside the room loop');
  const phase=(roomLoopTime(seconds)-start)/duration;
  return phase>0&&phase<1?Math.sin(phase*Math.PI)**2:0;
}
