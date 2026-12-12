// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import test from 'node:test';
import assert from 'node:assert/strict';
import {makeSeasonalSoundtrack} from '../public/room-seasonal-audio.js';
import {christmasSampleRate} from '../public/room-christmas-pcm.js';
import {loopSeconds} from '../public/room-christmas-score.js';
import {everydayTrack} from '../public/room-everyday-pcm.js';

const winter={value:'on',fresh:true},everyday={value:'off',fresh:true};
const sampleCount=Math.round(loopSeconds*christmasSampleRate);
function harness({pcm,everydayPcm}={}){
  const intervals=new Map(),timeouts=new Map();let sequence=0,contexts=0,renders=0;
  const context={state:'suspended',currentTime:0,nodes:[],buffers:[],resumes:0,closes:0,destination:{},
    async resume(){this.resumes++;this.state='running';},
    async suspend(){this.state='suspended';},async close(){this.closes++;this.state='closed';},
    createGain(){return node('gain');},createBiquadFilter(){return node('filter');},
    createAnalyser(){const value=node('analyser');value.frequencyBinCount=128;
      value.getByteFrequencyData=bytes=>bytes.fill(128);return value;},
    createOscillator(){return node('oscillator');},createBufferSource(){return node('buffer');},
    createBuffer(channels,length,rate){assert.ok(channels===1||channels===2);const data=Array.from({length:channels},()=>new Float32Array(length));
      const buffer={length,sampleRate:rate,numberOfChannels:channels,getChannelData:index=>data[index]};this.buffers.push(buffer);return buffer;}};
  function param(){return {value:0,calls:[],setValueAtTime(value,at){this.value=value;this.calls.push(['set',value,at]);},
    linearRampToValueAtTime(value,at){this.value=value;this.calls.push(['linear',value,at]);},
    exponentialRampToValueAtTime(value,at){this.value=value;this.calls.push(['exponential',value,at]);},
    setTargetAtTime(value,at,constant){this.value=value;this.calls.push(['target',value,at,constant]);},cancelScheduledValues(){}};}
  function node(kind){const value={kind,gain:param(),frequency:param(),connections:[],stops:[],starts:[],
    connect(target){this.connections.push(target);},disconnect(){this.connections=[];},
    start(at){this.starts.push(at);},stop(at){this.stops.push(at);}};
    if(kind==='oscillator')Object.defineProperty(value,'type',{set(type){assert.ok(['sine','triangle','square','sawtooth'].includes(type));},get(){return 'sine';}});
    context.nodes.push(value);return value;}
  const clock={every(fn){const id=++sequence;intervals.set(id,fn);return id;},cancelEvery:id=>intervals.delete(id),
    later(fn){const id=++sequence;timeouts.set(id,fn);return id;},cancelLater:id=>timeouts.delete(id)};
  const music=makeSeasonalSoundtrack({createContext:()=>{contexts++;return context;},clock,
    pcm:()=>{renders++;return pcm?pcm():new Int16Array(sampleCount).fill(123);},everydayPcm});
  return {music,context,intervals,timeouts,get contexts(){return contexts;},get renders(){return renders;},
    connectedSources:()=>context.nodes.filter(node=>['buffer','oscillator'].includes(node.kind)&&node.connections.length),
    finishFades(){context.currentTime+=.25;for(const [id,fn] of [...timeouts]){timeouts.delete(id);fn();}}};
}

test('accepted everyday stereo is unchanged, titled and driven by the audio clock across wraps',async()=>{
  const samples=new Int16Array(everydayTrack.frames*2);samples[0]=1234;samples[1]=-2345;
  samples[samples.length-2]=2;samples[samples.length-1]=-3;
  const h=harness({everydayPcm:()=>samples});
  assert.equal(h.contexts,0);assert.equal(await h.music.toggle(),true);
  const source=h.connectedSources()[0],buffer=source.buffer;
  assert.equal(source.kind,'buffer');assert.equal(source.loop,true);assert.equal(buffer.numberOfChannels,2);
  assert.equal(buffer.length,everydayTrack.frames);assert.equal(buffer.sampleRate,48000);
  for(const frame of [0,everydayTrack.frames-1])for(let channel=0;channel<2;channel++)
    assert.equal(buffer.getChannelData(channel)[frame],samples[frame*2+channel]/32768);
  assert.equal(h.intervals.size,0);assert.match(h.music.description,/After the Workbench/);
  h.context.currentTime=everydayTrack.frames/48000+1.01;
  const snapshot=h.music.getPlaybackSnapshot();
  assert.equal(snapshot.tracks[snapshot.index].title,everydayTrack.title);
  assert.equal(snapshot.tracks[snapshot.index].durationSeconds,everydayTrack.frames/48000);
  assert.ok(Math.abs(snapshot.elapsedSeconds-1)<1e-8);
  h.music.setVolume(0);h.music.setChristmasState(winter);
  assert.equal(h.music.playing,true);h.finishFades();
  h.music.setChristmasState({value:'on',fresh:false});h.finishFades();
  assert.equal(h.music.getPlaybackSnapshot().tracks[0].title,everydayTrack.title);
  assert.equal(h.context.buffers.filter(value=>value.numberOfChannels===2).length,1);
  await h.music.toggle();h.music.setChristmasState(winter);assert.equal(h.music.playing,false);
  await h.music.dispose();assert.equal(h.connectedSources().length,0);
});

test('invalid accepted PCM fails before replacing the current track',async()=>{
  const h=harness({everydayPcm:()=>new Int16Array(2)});h.music.setChristmasState(winter);
  await h.music.toggle();const source=h.connectedSources()[0];
  assert.throws(()=>h.music.setChristmasState(everyday),/Invalid everyday PCM/);
  assert.equal(h.music.selection,'christmas');assert.ok(h.connectedSources().includes(source));
  await h.music.dispose();
});

test('state changes never create an audio context or autoplay, including stale on',()=>{
  const h=harness();h.music.setChristmasState(winter);assert.equal(h.music.selection,'christmas');
  for(const record of [{value:'on',fresh:false},{value:'unknown',fresh:true},{value:'unavailable',fresh:true},everyday]){
    h.music.setChristmasState(record);assert.equal(h.music.selection,'everyday');assert.equal(h.music.playing,false);
  }
  assert.equal(h.contexts,0);assert.equal(h.renders,0);h.music.dispose();
});

test('opt-in seasonal loop uses shared PCM and returns to everyday synthesis on off/stale',async()=>{
  const h=harness();h.music.setChristmasState(winter);assert.equal(await h.music.toggle(),true);
  assert.equal(h.contexts,1);assert.equal(h.renders,1);assert.equal(h.intervals.size,0);
  const source=h.connectedSources()[0];assert.equal(source.kind,'buffer');assert.equal(source.loop,true);
  assert.equal(source.buffer.sampleRate,48000);assert.equal(source.buffer.length,sampleCount);
  assert.equal(source.buffer.getChannelData(0)[0],123/32768);
  h.music.setChristmasState(everyday);h.finishFades();
  assert.equal(h.music.selection,'everyday');assert.equal(h.intervals.size,1);
  assert.ok(h.connectedSources().every(node=>node.kind==='oscillator'));
  h.music.setChristmasState(winter);h.finishFades();assert.equal(h.renders,1,'PCM is cached, not regenerated every state update');
  assert.equal(h.music.setChristmasState(winter),false,'fresh acknowledgement does not restart music');
  h.music.setChristmasState({value:'on',fresh:false});h.finishFades();
  assert.equal(h.music.selection,'everyday');assert.equal(h.contexts,1);await h.music.dispose();
});

test('pause and zero volume survive mode changes without implicit resume',async()=>{
  const h=harness();h.music.setVolume(0);await h.music.toggle();
  const master=h.context.nodes[0];assert.equal(master.gain.value,0);
  h.music.setChristmasState(winter);assert.equal(master.gain.value,0);
  assert.equal(await h.music.toggle(),false);assert.equal(h.connectedSources().length,0);
  h.music.setChristmasState(everyday);h.music.setChristmasState(winter);
  assert.equal(h.context.resumes,1);assert.equal(h.music.playing,false);assert.equal(h.timeouts.size,0);
  await h.music.toggle();assert.equal(h.context.resumes,2);assert.equal(master.gain.value,0);await h.music.dispose();
});

test('rapid mode changes retain at most two track generations and one fade timer',async()=>{
  const h=harness();await h.music.toggle();
  for(let index=0;index<60;index++){
    h.music.setChristmasState(index%2===0?winter:everyday);
    assert.ok(h.connectedSources().length<=12);assert.ok(h.timeouts.size<=1);assert.ok(h.intervals.size<=1);
  }
  h.finishFades();assert.equal(h.contexts,1);assert.equal(h.renders,1);
  await h.music.dispose();assert.equal(h.connectedSources().length,0);assert.equal(h.timeouts.size,0);assert.equal(h.intervals.size,0);
});

test('bad seasonal preparation leaves the previous playing score and scheduler intact',async()=>{
  let broken=true;const h=harness({pcm:()=>broken?new Int16Array(2):new Int16Array(sampleCount)});
  await h.music.toggle();const original=h.connectedSources();
  assert.throws(()=>h.music.setChristmasState(winter),/Invalid seasonal PCM/);
  assert.equal(h.music.selection,'everyday');assert.equal(h.music.playing,true);
  assert.deepEqual(h.connectedSources(),original);assert.equal(h.intervals.size,1);
  broken=false;h.music.setChristmasState(winter);h.finishFades();assert.equal(h.music.selection,'christmas');
  await h.music.dispose();
});

test('suspended-tab scheduler skips backlog instead of creating thousands of voices',async()=>{
  const h=harness();await h.music.toggle();const before=h.context.nodes.length;
  h.context.currentTime=10000;for(const callback of h.intervals.values())callback();
  assert.ok(h.context.nodes.length-before<=12);await h.music.dispose();
});

test('invalid inputs and disposal fail closed; disposal during resume cannot start voices',async()=>{
  const h=harness();assert.throws(()=>h.music.setVolume(NaN),/Finite/);
  assert.throws(()=>h.music.setChristmasState({value:'on',fresh:'yes'}),/Validated/);
  assert.throws(()=>h.music.setChristmasState({value:'<script>',fresh:true}),/Validated/);
  let release;h.context.resume=()=>new Promise(resolve=>{release=()=>{h.context.state='running';resolve();};});
  const pending=h.music.toggle();await assert.rejects(h.music.toggle(),/in progress/);
  await h.music.dispose();release();assert.equal(await pending,false);
  assert.equal(h.connectedSources().length,0);assert.equal(h.intervals.size,0);assert.equal(h.context.closes,1);
  await assert.rejects(h.music.toggle(),/disposed/);assert.throws(()=>h.music.setChristmasState(winter),/disposed/);
});

test('player clock follows actual context and selected source; EQ is downstream of volume',async()=>{
  const h=harness();
  assert.equal(h.music.getPlaybackSnapshot().status,'unavailable');
  await h.music.toggle();h.context.currentTime=5.01;
  let value=h.music.getPlaybackSnapshot();
  assert.equal(value.tracks[0].id,'everyday');assert.equal(value.elapsedSeconds,5);
  assert.equal(value.status,'playing');assert.equal(value.levels.length,24);assert.equal(value.levels[0],128/255);
  const master=h.context.nodes[0],analyser=h.context.nodes.find(node=>node.kind==='analyser');
  assert.deepEqual(master.connections,[analyser]);assert.deepEqual(analyser.connections,[h.context.destination]);
  h.music.setVolume(0);assert.equal(h.music.getPlaybackSnapshot().levels,null);
  await h.music.toggle();h.context.currentTime=10;
  assert.equal(h.music.getPlaybackSnapshot().elapsedSeconds,5);assert.equal(h.music.getPlaybackSnapshot().status,'paused');
  h.music.setChristmasState(winter);assert.equal(h.music.getPlaybackSnapshot().status,'unavailable');
  await h.music.toggle();h.context.currentTime+=2.01;
  value=h.music.getPlaybackSnapshot();assert.equal(value.tracks[0].id,'christmas');assert.ok(Math.abs(value.elapsedSeconds-2)<1e-10);
  await h.music.dispose();assert.equal(h.music.getPlaybackSnapshot().status,'unavailable');
});

test('player describes the real outgoing score only during its audio-time fade',async()=>{
  const h=harness();await h.music.toggle();h.context.currentTime=2;
  assert.equal(h.music.getPlaybackSnapshot().transitionTitle,null);
  h.music.setChristmasState(winter);
  let value=h.music.getPlaybackSnapshot();
  assert.equal(value.tracks[0].id,'christmas');assert.equal(value.transitionTitle,'Original gentle synth sketch');
  h.context.currentTime=2.1;assert.equal(h.music.getPlaybackSnapshot().transitionTitle,'Original gentle synth sketch');
  h.context.currentTime=2.18;
  assert.equal(h.timeouts.size,1); // Intentionally do not execute cleanup.
  assert.equal(h.music.getPlaybackSnapshot().transitionTitle,null);
  h.music.setChristmasState(everyday);
  assert.equal(h.music.getPlaybackSnapshot().transitionTitle,'Original winter bells and felt piano');
  h.context.currentTime=2.2;h.music.setChristmasState(winter);
  assert.equal(h.music.getPlaybackSnapshot().transitionTitle,'Original gentle synth sketch');
  await h.music.toggle();assert.equal(h.music.getPlaybackSnapshot().transitionTitle,null);
  await h.music.dispose();
});
