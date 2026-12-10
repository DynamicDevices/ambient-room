// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original composition. Assisted-by: Briar.
// h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/
// Original winter music: no recordings, samples or arranged carol melodies.
export const stepSeconds = 60 / 66 / 2;
export const steps = 96;
export const loopSeconds = steps * stepSeconds;
const chords = [[48,55,59,64,74], [45,52,55,60,67], [41,48,52,57,67], [43,50,57,59,62]];

export function stepNotes(tick) {
  if (!Number.isSafeInteger(tick) || tick < 0) throw new TypeError('Nonnegative score step required');
  tick %= steps;
  const chord = chords[Math.floor(tick / 24)], notes = [];
  if (tick % 12 === 0) chord.forEach((note, i) => notes.push({note, delay:i*.045, length:5.2, level:.075, type:'felt'}));
  if (tick % 12 === 0) notes.push({note:chord[0]-12, delay:0, length:2.4, level:.105, type:'bass'});
  if ([2,7,10,16,21].includes(tick % 24)) {
    const index = [2,0,4,1,3][[2,7,10,16,21].indexOf(tick % 24)];
    notes.push({note:chord[index]+12, delay:0, length:3.1, level:.068, type:'bell'});
  }
  return notes;
}
