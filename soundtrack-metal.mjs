// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original procedural composition. Assisted-by: Briar.
// h/t Hans Scharler — ambient-room baseline inspired by https://cheerlights.com/live/
// Original eight-bar synth-metal riff: no samples or third-party recordings.
export function renderMetalWav() {
  const rate = 48000, seconds = 12, frames = rate * seconds, beat = 60 / 160;
  const left = new Float64Array(frames), right = new Float64Array(frames);
  let seed = 0x4d455441;
  const noise = () => {
    seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
    return (seed >>> 0) / 2147483648 - 1;
  };
  function add(start, duration, pan, level, voice) {
    const offset = Math.round(start * rate);
    const l = Math.sqrt((1 - pan) / 2) * level;
    const r = Math.sqrt((1 + pan) / 2) * level;
    for (let i = 0; i < Math.ceil(duration * rate); i++) {
      const sample = voice(i / rate, i), at = (offset + i) % frames;
      left[at] += sample * l; right[at] += sample * r;
    }
  }
  function guitar(start, midi, held, pan, detune) {
    const hz = 440 * 2 ** ((midi - 69) / 12) * detune;
    const size = Math.round(rate / hz), delay = new Float64Array(size);
    for (let i = 0; i < size; i++) delay[i] = noise();
    let cursor = 0, smooth = 0;
    add(start, held ? .48 : .19, pan, .36, (t, i) => {
      const raw = delay[cursor];
      delay[cursor] = .497 * (raw + delay[(cursor + 1) % size]);
      cursor = (cursor + 1) % size;
      const fifth = Math.sin(2 * Math.PI * hz * 1.5 * t);
      const octave = Math.sin(2 * Math.PI * hz * 2 * t);
      const drive = Math.tanh(5 * (raw + .24 * fifth + .12 * octave));
      smooth += .22 * (drive - smooth);
      const attack = Math.min(1, i / 90);
      return smooth * attack * Math.exp(-t / (held ? .17 : .045));
    });
  }
  function kick(start, level = .65) {
    add(start, .24, 0, level, t => {
      const phase = 47 * t + 95 * .018 * (1 - Math.exp(-t / .018));
      return Math.sin(2 * Math.PI * phase) * Math.exp(-t / .055)
        + .15 * noise() * Math.exp(-t / .003);
    });
  }
  function snare(start) {
    let last = 0;
    add(start, .23, .05, .5, t => {
      const n = noise(), high = n - last; last = n;
      return .45 * high * Math.exp(-t / .045)
        + .5 * Math.sin(2 * Math.PI * 185 * t) * Math.exp(-t / .025);
    });
  }
  function cymbal(start, open = false) {
    let last = 0;
    add(start, open ? .6 : .1, .3, open ? .12 : .085, t => {
      const n = noise(), high = n - last; last = n;
      return high * Math.exp(-t / (open ? .13 : .018));
    });
  }
  const riff = [0, 0, 0, 3, 0, 0, 1, 0, 0, 0, 6, 5, 0, 3, 1, -2];
  for (let eighth = 0; eighth < 64; eighth++) {
    const t = eighth * beat / 2, step = eighth % 16;
    const midi = 40 + riff[step], held = step === 3 || step === 11 || step === 15;
    guitar(t, midi, held, -.8, .998);
    guitar(t + .004, midi, held, .8, 1.002);
    const hz = 440 * 2 ** ((midi - 81) / 12);
    add(t, .21, 0, .34, s => Math.tanh(1.7 * Math.sin(2 * Math.PI * hz * s))
      * Math.min(1, s / .002) * Math.exp(-s / .085));
    cymbal(t);
    if (eighth % 8 === 0) cymbal(t, true);
    if (eighth % 8 === 2 || eighth % 8 === 6) snare(t);
    if (![2, 6].includes(eighth % 8)) kick(t, .52);
    if (eighth % 8 === 4 || eighth % 8 === 7) kick(t + beat / 4, .4);
  }
  let peak = 0;
  for (let i = 0; i < frames; i++) peak = Math.max(peak, Math.abs(left[i]), Math.abs(right[i]));
  const gain = .86 / peak, wav = Buffer.alloc(44 + frames * 4);
  wav.write('RIFF', 0); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
  wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(2, 22);
  wav.writeUInt32LE(rate, 24); wav.writeUInt32LE(rate * 4, 28);
  wav.writeUInt16LE(4, 32); wav.writeUInt16LE(16, 34);
  wav.write('data', 36); wav.writeUInt32LE(frames * 4, 40);
  for (let i = 0; i < frames; i++) {
    const fade = Math.min(1, i / 240, (frames - 1 - i) / 240);
    wav.writeInt16LE(Math.round(left[i] * gain * fade * 32767), 44 + i * 4);
    wav.writeInt16LE(Math.round(right[i] * gain * fade * 32767), 46 + i * 4);
  }
  return wav;
}
