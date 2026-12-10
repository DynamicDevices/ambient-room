// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original composition. Assisted-by: Briar.
// h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/
import {stepSeconds,stepNotes,noteHz} from './room-score.js';
import {christmasSampleRate} from './room-christmas-pcm.js';
import {loopSeconds as christmasLoopSeconds} from './room-christmas-score.js';
import {prepareChristmasPcm16} from './room-christmas-prepare.js';

// Browser entry point: composition happens on a dedicated worker before controls
// select this candidate. This never creates an audio context or starts playback.
export async function prepareSeasonalSoundtrack({signal,createWorker,...options}={}) {
  const samples=await prepareChristmasPcm16({signal,createWorker});
  return makeSeasonalSoundtrack({...options,pcm:()=>samples});
}

// Local candidate: not selected by room3d or the sender while listener acceptance
// is outstanding. One opt-in context plays either score, with bounded fades.
export function makeSeasonalSoundtrack({createContext,clock,pcm}={}) {
  if(typeof pcm!=='function')throw new TypeError('Prepare seasonal PCM off the main thread first');
  createContext??=()=>{
    const AudioContext=globalThis.AudioContext||globalThis.webkitAudioContext;
    if(!AudioContext)throw new Error('Web Audio is unavailable in this browser');
    return new AudioContext();
  };
  clock??={every:(fn,delay)=>globalThis.setInterval(fn,delay),cancelEvery:id=>globalThis.clearInterval(id),
    later:(fn,delay)=>globalThis.setTimeout(fn,delay),cancelLater:id=>globalThis.clearTimeout(id)};
  let context,master,buffer,current,retiring,cleanup,starting=false,disposed=false;
  let playing=false,volume=.35,requested='everyday';
  const tracks=new Set();
  function destroy(track) {
    if(!track||!tracks.delete(track))return;
    clock.cancelEvery(track.timer);
    track.gain.gain.cancelScheduledValues(context.currentTime);
    track.gain.gain.setValueAtTime(0,context.currentTime);
    for(const [source,extras] of track.sources){
      source.onended=null;
      try {source.stop(context.currentTime);} catch(error) {if(error.name!=='InvalidStateError')throw error;}
      source.disconnect();for(const extra of extras)extra.disconnect();
    }
    track.sources.clear();track.filter?.disconnect();track.output?.disconnect();track.gain.disconnect();
  }
  function clearTracks() {
    clock.cancelLater(cleanup);cleanup=undefined;
    for(const track of tracks)destroy(track);
    current=retiring=undefined;
  }
  function attach(track,source,extras=[]) {
    track.sources.set(source,extras);
    source.onended=()=>{track.sources.delete(source);source.disconnect();for(const extra of extras)extra.disconnect();};
  }
  function christmasBuffer() {
    if(!buffer){
      const samples=pcm();
      if(!(samples instanceof Int16Array)||samples.length!==Math.round(christmasLoopSeconds*christmasSampleRate))throw new Error('Invalid seasonal PCM');
      const candidate=context.createBuffer(1,samples.length,christmasSampleRate),channel=candidate.getChannelData(0);
      for(let index=0;index<samples.length;index++)channel[index]=samples[index]/32768;
      buffer=candidate;
    }
    return buffer;
  }
  function schedule(track) {
    if(track.next<context.currentTime-.18)track.next=context.currentTime+.01;
    while(track.next<context.currentTime+.18){
      for(const event of stepNotes(track.tick)){
        const source=context.createOscillator(),gain=context.createGain(),at=track.next+(event.delay||0);
        if(event.type==='kick'){
          source.frequency.setValueAtTime(100,at);source.frequency.exponentialRampToValueAtTime(38,at+.12);
          gain.gain.setValueAtTime(.14,at);gain.gain.exponentialRampToValueAtTime(.0001,at+.18);
        }else{
          source.type=event.type;source.frequency.value=noteHz(event.note);
          gain.gain.setValueAtTime(0,at);gain.gain.linearRampToValueAtTime(event.level,at+.04);
          gain.gain.exponentialRampToValueAtTime(.0001,at+event.length);
        }
        source.connect(gain);gain.connect(track.output);attach(track,source,[gain]);
        source.start(at);source.stop(at+(event.type==='kick'?.2:event.length+.05));
      }
      track.next+=stepSeconds;track.tick++;
    }
  }
  function switchTrack() {
    // Prepare before altering active audio; reject malformed PCM transactionally.
    const prepared=requested==='christmas'?christmasBuffer():null,at=context.currentTime;
    clock.cancelLater(cleanup);cleanup=undefined;destroy(retiring);retiring=undefined;
    const track={gain:context.createGain(),sources:new Map(),tick:0,next:at+.01};
    track.gain.connect(master);track.gain.gain.setValueAtTime(0,at);track.gain.gain.linearRampToValueAtTime(1,at+.18);
    tracks.add(track);
    try{
      if(prepared){
        const source=context.createBufferSource();source.buffer=prepared;source.loop=true;
        source.connect(track.gain);attach(track,source);source.start(at+.01);
      }else{
        track.output=context.createGain();track.output.gain.value=.30;
        track.filter=context.createBiquadFilter();track.filter.type='lowpass';track.filter.frequency.value=2300;
        track.output.connect(track.filter);track.filter.connect(track.gain);
        schedule(track);track.timer=clock.every(()=>schedule(track),90);
      }
    }catch(error){destroy(track);throw error;}
    if(current){
      retiring=current;clock.cancelEvery(retiring.timer);
      retiring.gain.gain.cancelScheduledValues(at);retiring.gain.gain.setValueAtTime(retiring.gain.gain.value,at);
      retiring.gain.gain.linearRampToValueAtTime(0,at+.18);
      const previous=retiring;
      cleanup=clock.later(()=>{destroy(previous);if(retiring===previous)retiring=undefined;cleanup=undefined;},220);
    }
    current=track;
  }
  return {
    get playing(){return playing;},
    get selection(){return requested;},
    get description(){return requested==='christmas'?'Original gentle winter bells and felt piano · 66 BPM':'Original gentle synth sketch · 72 BPM';},
    // Missing/stale Christmas state returns to everyday music, not a claim that
    // the real helper is off. Changing state never starts audio by itself.
    setChristmasState({value='unknown',fresh=false}={}) {
      if(disposed)throw new Error('Soundtrack is disposed');
      if(!['on','off','unknown','unavailable'].includes(value)||typeof fresh!=='boolean')throw new TypeError('Validated Christmas state required');
      const next=fresh&&value==='on'?'christmas':'everyday';
      if(next===requested)return false;
      const previous=requested;requested=next;
      if(playing)try{switchTrack();}catch(error){requested=previous;throw error;}
      return true;
    },
    async toggle() {
      if(disposed)throw new Error('Soundtrack is disposed');
      if(starting)throw new Error('Audio start is in progress');
      if(playing){clearTracks();playing=false;await context.suspend();return false;}
      starting=true;
      try{
        if(!context){context=createContext();master=context.createGain();master.gain.value=volume;master.connect(context.destination);}
        await context.resume();if(disposed)return false;
        if(context.state!=='running')throw new Error('Audio could not start');
        switchTrack();playing=true;return true;
      }finally{starting=false;}
    },
    setVolume(value) {
      if(disposed)throw new Error('Soundtrack is disposed');
      if(typeof value!=='number'||!Number.isFinite(value))throw new TypeError('Finite volume required');
      volume=Math.max(0,Math.min(1,value));
      if(master)master.gain.setTargetAtTime(volume,context.currentTime,.08);
    },
    dispose() {
      if(disposed)return;
      disposed=true;playing=false;
      if(context){clearTracks();return context.close();}
    }
  };
}
