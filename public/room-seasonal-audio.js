// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Original composition. Assisted-by: Briar.
// h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/
import {stepSeconds,stepNotes,noteHz,loopSeconds as everydayLoopSeconds} from './room-score.js';
import {playerSnapshot} from './room-player-display.js';
import {christmasSampleRate} from './room-christmas-pcm.js';
import {loopSeconds as christmasLoopSeconds} from './room-christmas-score.js';
import {prepareChristmasPcm16} from './room-christmas-prepare.js';
import {prepareEverydayPcm16} from './room-everyday-prepare.js';
import {everydayTrack} from './room-everyday-pcm.js';

// Browser entry point: composition happens on a dedicated worker before controls
// select this candidate. This never creates an audio context or starts playback.
export async function prepareSeasonalSoundtrack({signal,createWorker,createEverydayWorker,...options}={}) {
  const samples=await prepareChristmasPcm16({signal,createWorker});
  const everyday=await prepareEverydayPcm16({signal,createWorker:createEverydayWorker});
  return makeSeasonalSoundtrack({...options,pcm:()=>samples,everydayPcm:()=>everyday});
}

// Browser source selects this via room-music-controls; the frozen served bundle
// and YouTube sender are not changed by that source edit. One opt-in context
// plays either score, with bounded fades. Listener acceptance is still required.
export function makeSeasonalSoundtrack({createContext,clock,pcm,everydayPcm}={}) {
  if(typeof pcm!=='function')throw new TypeError('Prepare seasonal PCM off the main thread first');
  if(everydayPcm!==undefined&&typeof everydayPcm!=='function')throw new TypeError('Prepared everyday PCM required');
  createContext??=()=>{
    const AudioContext=globalThis.AudioContext||globalThis.webkitAudioContext;
    if(!AudioContext)throw new Error('Web Audio is unavailable in this browser');
    return new AudioContext();
  };
  clock??={every:(fn,delay)=>globalThis.setInterval(fn,delay),cancelEvery:id=>globalThis.clearInterval(id),
    later:(fn,delay)=>globalThis.setTimeout(fn,delay),cancelLater:id=>globalThis.clearTimeout(id)};
  let context,master,analyser,frequencyBins,buffer,everydayBuffer,current,retiring,cleanup,starting=false,disposed=false,lastPlayback=null;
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
  function acceptedEverydayBuffer(){
    if(!everydayBuffer){
      const samples=everydayPcm();
      if(!(samples instanceof Int16Array)||samples.length!==everydayTrack.frames*2)throw new Error('Invalid everyday PCM');
      const candidate=context.createBuffer(2,everydayTrack.frames,everydayTrack.rate);
      for(let channel=0;channel<2;channel++){
        const output=candidate.getChannelData(channel);
        for(let i=0;i<output.length;i++)output[i]=samples[i*2+channel]/32768;
      }
      everydayBuffer=candidate;
    }
    return everydayBuffer;
  }
  function switchTrack() {
    // Prepare before altering active audio; reject malformed PCM transactionally.
    const prepared=requested==='christmas'?christmasBuffer():everydayPcm?acceptedEverydayBuffer():null,at=context.currentTime;
    clock.cancelLater(cleanup);cleanup=undefined;destroy(retiring);retiring=undefined;
    const track={gain:context.createGain(),sources:new Map(),tick:0,next:at+.01,startedAt:at+.01,fadeUntil:at+.18,kind:requested};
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
  function getPlaybackSnapshot(){
    const kind=current?.kind??requested;
    const trackTitle=kind=>kind==='christmas'?'Original winter bells and felt piano':everydayPcm?everydayTrack.title:'Original gentle synth sketch';
    const title=trackTitle(kind);
    const durationSeconds=kind==='christmas'?christmasLoopSeconds:everydayPcm?everydayTrack.frames/everydayTrack.rate:everydayLoopSeconds;
    const active=playing&&!disposed&&context?.state==='running';
    const positionSeconds=current?Math.max(0,context.currentTime-current.startedAt):lastPlayback;
    let levels=null;
    if(active&&analyser&&volume>0){
      analyser.getByteFrequencyData(frequencyBins);
      levels=Array.from({length:24},(_,column)=>{
        const start=Math.floor(column*frequencyBins.length/24),end=Math.floor((column+1)*frequencyBins.length/24);
        let peak=0;for(let i=start;i<end;i++)peak=Math.max(peak,frequencyBins[i]);return peak/255;
      });
    }
    // Audio time, not the cleanup timer: throttled background timers must not
    // keep the outgoing score on screen after its scheduled fade has ended.
    const transitionTitle=active&&retiring&&context.currentTime<current.fadeUntil?trackTitle(retiring.kind):null;
    return playerSnapshot({playlist:[{id:kind,title,durationSeconds}],positionSeconds,
      known:!disposed&&positionSeconds!==null,playing:active,levels,transitionTitle});
  }
  return {
    getPlaybackSnapshot,
    get playing(){return playing;},
    get selection(){return requested;},
    get description(){return requested==='christmas'?'Original gentle winter bells and felt piano · 66 BPM':everydayPcm?'After the Workbench · original mellow organ groove · 72 BPM':'Original gentle synth sketch · 72 BPM';},
    // Missing/stale Christmas state returns to everyday music, not a claim that
    // the real helper is off. Changing state never starts audio by itself.
    setChristmasState({value='unknown',fresh=false}={}) {
      if(disposed)throw new Error('Soundtrack is disposed');
      if(!['on','off','unknown','unavailable'].includes(value)||typeof fresh!=='boolean')throw new TypeError('Validated Christmas state required');
      const next=fresh&&value==='on'?'christmas':'everyday';
      if(next===requested)return false;
      const previous=requested;requested=next;
      if(playing)try{switchTrack();}catch(error){requested=previous;throw error;}
      else lastPlayback=null;
      return true;
    },
    async toggle() {
      if(disposed)throw new Error('Soundtrack is disposed');
      if(starting)throw new Error('Audio start is in progress');
      if(playing){lastPlayback=Math.max(0,context.currentTime-current.startedAt);clearTracks();playing=false;await context.suspend();return false;}
      starting=true;
      try{
        if(!context){
          context=createContext();master=context.createGain();master.gain.value=volume;
          // Measure after volume, never from random values or scheduled notes.
          if(typeof context.createAnalyser==='function'){
            analyser=context.createAnalyser();analyser.fftSize=256;analyser.smoothingTimeConstant=.65;
            frequencyBins=new Uint8Array(analyser.frequencyBinCount);master.connect(analyser);analyser.connect(context.destination);
          }else master.connect(context.destination);
        }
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
      buffer=everydayBuffer=undefined;pcm=everydayPcm=undefined;
      if(context){clearTracks();analyser?.disconnect();master.disconnect();return context.close();}
    }
  };
}
