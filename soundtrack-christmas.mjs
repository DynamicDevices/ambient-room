// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original procedural composition. Assisted-by: Briar.
// h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/
import {christmasSampleRate,renderChristmasPcm16} from './public/room-christmas-pcm.js';

// Separate candidate: never replace the accepted everyday soundtrack implicitly.
export function renderChristmasSoundtrackWav() {
  const rate=christmasSampleRate,pcm=renderChristmasPcm16(),count=pcm.length;
  const wav=Buffer.alloc(44+count*2);
  wav.write('RIFF',0);wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
  wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
  wav.writeUInt32LE(rate,24);wav.writeUInt32LE(rate*2,28);
  wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(count*2,40);
  for(let i=0;i<count;i++) {
    wav.writeInt16LE(pcm[i],44+i*2);
  }
  return wav;
}
