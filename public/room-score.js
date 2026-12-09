// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original composition. Assisted-by: Briar.
export const stepSeconds = 60 / 72 / 2;
export const loopSeconds = 64 * stepSeconds;
const chords = [[48,55,59,64],[45,52,55,60],[41,48,52,57],[43,50,55,59]];
export const noteHz = note => 440 * 2 ** ((note - 69) / 12);

// One score for interactive Web Audio and the server's broadcast soundtrack.
export function stepNotes(tick) {
  const chord = chords[Math.floor(tick / 16) % chords.length];
  const notes = [];
  if (tick % 8 === 0) chord.forEach((note, i) => notes.push({ note, delay: i * .025, length: 3.1, level: .10, type: 'triangle' }));
  if (tick % 4 === 0) notes.push({ note: chord[0] - 12, delay: 0, length: .65, level: .21, type: 'sine' });
  if (tick % 2 === 0) notes.push({ delay: 0, length: .2, level: .14, type: 'kick' });
  if ([3,7,10,14].includes(tick % 16)) notes.push({ note: chord[(Math.floor(tick / 2) + 1) % 4] + 12, delay: 0, length: .85, level: .075, type: 'sine' });
  return notes;
}
