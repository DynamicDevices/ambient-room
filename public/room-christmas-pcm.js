// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original composition. Assisted-by: Briar.
// h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/
import {steps,stepSeconds,loopSeconds,stepNotes} from './room-christmas-score.js';
import {noteHz} from './room-score.js';

export const christmasSampleRate=48000;

// Shared by the local browser preview and WAV renderer: the exact same score,
// instruments and PCM rounding, not a second approximate seasonal arrangement.
export function renderChristmasPcm16() {
  const rate=christmasSampleRate,count=Math.round(loopSeconds*rate),samples=new Float64Array(count);
  for(let tick=0;tick<steps;tick++)for(const event of stepNotes(tick)) {
    const start=Math.round((tick*stepSeconds+event.delay)*rate),frequency=noteHz(event.note);
    for(let i=0,length=Math.ceil(event.length*rate);i<length;i++) {
      const t=i/rate,phase=2*Math.PI*frequency*t;
      const attack=event.type==='bell'?.018:event.type==='felt'?.06:.12;
      const envelope=Math.min(1,t/attack)*Math.exp(-t/(event.type==='felt'?1.5:event.type==='bell'?.75:.8));
      const tail=Math.min(1,(event.length-t)/.18);
      const wave=event.type==='bell'?
        Math.sin(phase)+.28*Math.sin(phase*2.01)*Math.exp(-t*1.6)+.09*Math.sin(phase*4.19)*Math.exp(-t*3):
        event.type==='felt'?Math.sin(phase)+.18*Math.sin(phase*2)+.04*Math.sin(phase*3):Math.sin(phase);
      samples[(start+i)%count]+=wave*envelope*tail*event.level*.32;
    }
  }
  const alpha=1-Math.exp(-2*Math.PI*3200/rate),pcm=new Int16Array(count);
  let filtered=0;
  for(const sample of samples)filtered+=alpha*(sample-filtered);
  for(let i=0;i<count;i++) {
    filtered+=alpha*(samples[i]-filtered);
    if(!Number.isFinite(filtered)||Math.abs(filtered)>=1)throw new Error('Christmas score exceeded PCM headroom');
    pcm[i]=Math.round(filtered*32767);
  }
  return pcm;
}
