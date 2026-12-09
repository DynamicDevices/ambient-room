// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original procedural composition. Assisted-by: Briar.
import { stepSeconds, stepNotes, noteHz } from './room-score.js';
export function makeSoundtrack() {
  let context, output, timer, tick = 0, next = 0, volume = .35, playing = false;
  function tone(note, at, length, level, type = 'sine') {
    const oscillator = context.createOscillator(), envelope = context.createGain();
    oscillator.type = type; oscillator.frequency.value = noteHz(note);
    envelope.gain.setValueAtTime(0, at); envelope.gain.linearRampToValueAtTime(level, at + .04);
    envelope.gain.exponentialRampToValueAtTime(.0001, at + length);
    oscillator.connect(envelope); envelope.connect(output);
    oscillator.start(at); oscillator.stop(at + length + .05);
  }
  function schedule() {
    while (next < context.currentTime + .18) {
      for (const event of stepNotes(tick)) {
        if (event.type !== 'kick') {
          tone(event.note, next + event.delay, event.length, event.level, event.type);
          continue;
        }
        const kick = context.createOscillator(), gain = context.createGain();
        kick.frequency.setValueAtTime(100, next); kick.frequency.exponentialRampToValueAtTime(38, next + .12);
        gain.gain.setValueAtTime(.14, next); gain.gain.exponentialRampToValueAtTime(.0001, next + .18);
        kick.connect(gain); gain.connect(output); kick.start(next); kick.stop(next + .2);
      }
      next += stepSeconds; tick++;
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
