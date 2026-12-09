// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original procedural composition. Assisted-by: Briar.
export function makeSoundtrack() {
  let context, output, timer, tick = 0, next = 0, volume = .35, playing = false;
  const chords = [[48,55,59,64],[45,52,55,60],[41,48,52,57],[43,50,55,59]];
  const hz = note => 440 * 2 ** ((note - 69) / 12);
  function tone(note, at, length, level, type = 'sine') {
    const oscillator = context.createOscillator(), envelope = context.createGain();
    oscillator.type = type; oscillator.frequency.value = hz(note);
    envelope.gain.setValueAtTime(0, at); envelope.gain.linearRampToValueAtTime(level, at + .04);
    envelope.gain.exponentialRampToValueAtTime(.0001, at + length);
    oscillator.connect(envelope); envelope.connect(output);
    oscillator.start(at); oscillator.stop(at + length + .05);
  }
  function schedule() {
    const step = 60 / 72 / 2;
    while (next < context.currentTime + .18) {
      const chord = chords[Math.floor(tick / 16) % chords.length];
      if (tick % 8 === 0) chord.forEach((note, i) => tone(note, next + i * .025, 3.1, .10, 'triangle'));
      if (tick % 4 === 0) tone(chord[0] - 12, next, .65, .21);
      if (tick % 2 === 0) {
        const kick = context.createOscillator(), gain = context.createGain();
        kick.frequency.setValueAtTime(100, next); kick.frequency.exponentialRampToValueAtTime(38, next + .12);
        gain.gain.setValueAtTime(.14, next); gain.gain.exponentialRampToValueAtTime(.0001, next + .18);
        kick.connect(gain); gain.connect(output); kick.start(next); kick.stop(next + .2);
      }
      if ([3,7,10,14].includes(tick % 16)) tone(chord[(Math.floor(tick / 2) + 1) % 4] + 12, next, .85, .075);
      next += step; tick++;
    }
  }
  return {
    get playing() { return playing; },
    async toggle() {
      if (playing) { clearInterval(timer); timer = undefined; await context.suspend(); playing = false; return false; }
      if (!context) {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) throw new Error('Web Audio is unavailable in this browser');
        context = new AudioContext();
        const gain = context.createGain(), filter = context.createBiquadFilter();
        filter.type = 'lowpass'; filter.frequency.value = 2300;
        gain.gain.value = volume * .30; gain.connect(filter); filter.connect(context.destination); output = gain;
      }
      await context.resume();
      if (context.state !== 'running') throw new Error('Audio could not start');
      next = context.currentTime + .05; playing = true; schedule(); timer = setInterval(schedule, 90);
      return true;
    },
    setVolume(value) { volume = Math.max(0, Math.min(1, value)); if (output) output.gain.setTargetAtTime(volume * .30, context.currentTime, .08); },
    dispose() { clearInterval(timer); playing = false; context?.close(); }
  };
}
