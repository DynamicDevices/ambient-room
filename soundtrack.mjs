// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original procedural composition. Assisted-by: Briar.
import { loopSeconds, stepSeconds, stepNotes, noteHz } from './public/room-score.js';

// Bounded, deterministic, mono PCM loop. No microphones or external recordings.
export function renderSoundtrackWav() {
  const rate = 48000, count = Math.round(loopSeconds * rate);
  const samples = new Float64Array(count);
  for (let tick = 0; tick < 64; tick++) {
    for (const event of stepNotes(tick)) {
      const start = Math.round((tick * stepSeconds + event.delay) * rate);
      const length = Math.ceil(event.length * rate);
      const frequency = event.note === undefined ? 0 : noteHz(event.note);
      for (let i = 0; i < length; i++) {
        const t = i / rate;
        let wave, envelope;
        if (event.type === 'kick') {
          const sweep = Math.log(38 / 100) / .12;
          const phase = t < .12 ? 100 * Math.expm1(sweep * t) / sweep
            : 100 * Math.expm1(sweep * .12) / sweep + 38 * (t - .12);
          wave = Math.sin(2 * Math.PI * phase);
          envelope = event.level * (.0001 / event.level) ** (t / .18);
        } else {
          const phase = 2 * Math.PI * frequency * t;
          wave = event.type === 'triangle' ? 2 / Math.PI * Math.asin(Math.sin(phase)) : Math.sin(phase);
          envelope = t < .04 ? event.level * t / .04
            : event.level * (.0001 / event.level) ** ((t - .04) / (event.length - .04));
        }
        // Wrap decay tails into the beginning so the full progression loops.
        samples[(start + i) % count] += wave * envelope * .105;
      }
    }
  }
  const alpha = 1 - Math.exp(-2 * Math.PI * 2300 / rate);
  let filtered = 0;
  // Warm the filter through one loop to make its boundary periodic too.
  for (const sample of samples) filtered += alpha * (sample - filtered);
  const wav = Buffer.alloc(44 + count * 2);
  wav.write('RIFF', 0); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
  wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(rate, 24); wav.writeUInt32LE(rate * 2, 28);
  wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
  wav.write('data', 36); wav.writeUInt32LE(count * 2, 40);
  for (let i = 0; i < count; i++) {
    filtered += alpha * (samples[i] - filtered);
    wav.writeInt16LE(Math.round(Math.max(-1, Math.min(1, filtered)) * 32767), 44 + i * 2);
  }
  return wav;
}
