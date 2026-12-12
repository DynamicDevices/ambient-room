// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
// Normalised preview values, not an MQTT client or a claim of live freshness.
const power = Object.freeze(['on', 'off', 'unknown', 'unavailable']);
const display = Object.freeze(['off', 'project', 'code', 'printing', 'music', 'unknown', 'unavailable']);
const printer = Object.freeze(['idle', 'printing', 'paused', 'complete', 'fault', 'unknown', 'unavailable']);
export const ROOM_CHANNELS = Object.freeze({
  'lights.tall': power, 'lights.small': power,
  'lights.soldering': power, 'lights.ceiling': power,
  'monitors.working': display, 'monitors.soldering': display,
  'outside.time': Object.freeze(['day', 'dusk', 'night']),
  'outside.weather': Object.freeze(['clear', 'cloud', 'rain', 'storm', 'unknown']),
  'printers.a1': printer, 'printers.h2c': printer,
  'panda.presence': Object.freeze(['present', 'absent', 'unknown']),
  'riley.presence': Object.freeze(['present', 'absent', 'unknown']),
  'christmas.mode': Object.freeze(['off', 'on']),
  'wardrobe.door': Object.freeze(['open', 'closed']),
  'scalextric.mode': Object.freeze(['off', 'on']),
  'heating.demand': power,
});

export function createPreviewState() {
  return {
    schema: 1, source: 'preview',
    lights: { tall: 'on', small: 'on', soldering: 'on', ceiling: 'on' },
    monitors: { working: 'project', soldering: 'code' },
    outside: { time: 'dusk', weather: 'clear' },
    printers: { a1: 'unknown', h2c: 'unknown' },
    panda: { presence: 'unknown' }, heating: { demand: 'unknown' },
    riley: { presence: 'unknown' }, christmas: { mode: 'on' },
    wardrobe: { door: 'closed' },
    scalextric: { mode: 'off' },
  };
}

export function setPreviewValue(state, channel, value) {
  if (!state || state.schema !== 1 || state.source !== 'preview') throw new TypeError('Preview state required');
  if (typeof channel !== 'string' || !Object.hasOwn(ROOM_CHANNELS, channel)
      || !ROOM_CHANNELS[channel].includes(value)) throw new TypeError('Unsupported room value');
  const [group, key] = channel.split('.');
  return { ...state, [group]: { ...state[group], [key]: value } };
}
