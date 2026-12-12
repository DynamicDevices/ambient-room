// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {bindRoomMusic} from '../public/room-music-controls.js';

const on={value:'on',fresh:true},off={value:'off',fresh:true};
class Element extends EventTarget {
  value='35';textContent='';disabled=false;attributes={};
  setAttribute(name,value){this.attributes[name]=value;}
}
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function harness(options={}) {
  const button=new Element(),volume=new Element(),status=new Element();
  const candidate={playing:false,selection:'everyday',values:[],states:[],toggles:0,disposed:0,
    get description(){return this.selection==='christmas'?'Original winter bells':'Original everyday synth';},
    setVolume(value){this.values.push(value);},
    setChristmasState(record){this.states.push({...record});this.selection=record.fresh&&record.value==='on'?'christmas':'everyday';},
    async toggle(){this.toggles++;this.playing=!this.playing;return this.playing;},
    dispose(){this.disposed++;this.playing=false;}};
  let prepares=0,signal;
  const binding=bindRoomMusic({button,volume,status,prepare:({signal:value})=>{
    prepares++;signal=value;return options.prepare?options.prepare(candidate):Promise.resolve(candidate);
  },enabled:options.enabled??true});
  return {button,volume,status,binding,candidate,get prepares(){return prepares;},get signal(){return signal;}};
}

test('preparation and mode changes cannot autoplay; latest volume/state apply when ready',async()=>{
  const pending=deferred(),h=harness({prepare:()=>pending.promise});
  h.binding.setChristmasState(on);h.volume.value='18';h.volume.dispatchEvent(new Event('input'));
  assert.equal(h.button.disabled,true);h.button.dispatchEvent(new Event('click'));assert.equal(h.candidate.toggles,0);
  await tick();pending.resolve(h.candidate);assert.equal(await h.binding.ready,true);
  assert.equal(h.button.disabled,false);assert.equal(h.candidate.playing,false);
  assert.deepEqual(h.candidate.values,[.18]);assert.deepEqual(h.candidate.states,[on]);h.binding.dispose();
});

test('ready click enters toggle synchronously and displays the actual score; state transitions keep playback',async()=>{
  const h=harness();await h.binding.ready;h.binding.setChristmasState(on);
  h.button.dispatchEvent(new Event('click'));assert.equal(h.candidate.toggles,1);
  await tick();assert.equal(h.button.attributes['aria-pressed'],'true');assert.match(h.status.textContent,/winter bells/);
  assert.match(h.status.textContent,/not part of a broadcast/);
  h.binding.setChristmasState({value:'on',fresh:false});assert.equal(h.candidate.playing,true);
  assert.match(h.status.textContent,/everyday synth/);assert.equal(h.candidate.toggles,1);
  h.binding.setChristmasState(on);h.button.dispatchEvent(new Event('click'));await tick();
  assert.equal(h.button.attributes['aria-pressed'],'false');assert.match(h.status.textContent,/paused/);
  h.binding.setChristmasState(off);assert.equal(h.candidate.playing,false);h.binding.dispose();
});

test('capture skips worker preparation and all playback',async()=>{
  const h=harness({enabled:false});assert.equal(await h.binding.ready,false);assert.equal(h.prepares,0);
  h.button.dispatchEvent(new Event('click'));assert.equal(h.candidate.toggles,0);assert.equal(h.button.disabled,true);
  h.binding.dispose();
});

test('closing during preparation cancels and disposes a late result without enabling controls',async()=>{
  const pending=deferred(),h=harness({prepare:()=>pending.promise});await tick();
  h.binding.dispose();h.binding.dispose();assert.equal(h.signal.aborted,true);
  pending.resolve(h.candidate);assert.equal(await h.binding.ready,false);
  assert.equal(h.candidate.disposed,1);assert.equal(h.button.disabled,true);
});

test('worker failure is visible without enabling a broken control',async()=>{
  const h=harness({prepare:()=>Promise.reject(new Error('worker blocked'))});
  assert.equal(await h.binding.ready,false);assert.match(h.status.textContent,/worker blocked/);
  assert.equal(h.button.disabled,true);h.binding.dispose();
});

test('playback failure permits another user click; scene-state update failure stays in audio UI',async()=>{
  const h=harness();await h.binding.ready;
  h.candidate.toggle=async()=>{throw new Error('resume denied');};h.button.dispatchEvent(new Event('click'));await tick();
  assert.equal(h.button.disabled,false);assert.match(h.status.textContent,/resume denied/);
  h.candidate.setChristmasState=()=>{throw new Error('score unavailable');};
  assert.doesNotThrow(()=>h.binding.setChristmasState(on));assert.match(h.status.textContent,/score unavailable/);
  h.binding.dispose();
});

test('volume and disposal preserve user intent and remove handlers',async()=>{
  const h=harness();await h.binding.ready;h.volume.value='0';h.volume.dispatchEvent(new Event('input'));
  assert.equal(h.candidate.values.at(-1),0);assert.throws(()=>h.binding.setChristmasState({value:'rain',fresh:true}));
  h.binding.dispose();h.volume.value='80';h.volume.dispatchEvent(new Event('input'));h.button.dispatchEvent(new Event('click'));
  assert.equal(h.candidate.values.at(-1),0);assert.equal(h.candidate.toggles,0);assert.equal(h.candidate.disposed,1);
});

test('scene selects seasonal controls and local server allowlists the entire worker module graph',async()=>{
  const source=await readFile(new URL('../public/room3d.js',import.meta.url),'utf8');
  assert.match(source,/bindRoomMusic/);assert.match(source,/enabled:!captureMode/);assert.doesNotMatch(source,/makeSoundtrack/);
  assert.match(source,/setPreviewValue\(roomState,'monitors\.soldering',event\.target\.value\)/);
  assert.match(source,/concat\(\['bench-display','time'/);
  const page=await readFile(new URL('../public/room3d.html',import.meta.url),'utf8');
  assert.match(page,/<select id="bench-display">/);assert.match(page,/<option value="music">Retro music player<\/option>/);
  const server=await readFile(new URL('../server.mjs',import.meta.url),'utf8');
  for(const name of ['room-christmas-pcm-worker.js','room-christmas-pcm.js','room-christmas-score.js','room-score.js',
    'room-everyday-pcm-worker.js','room-everyday-pcm.js','after-the-workbench.wav']){
    const type=name.endsWith('.wav')?'audio/wav':'text/javascript; charset=utf-8';
    assert.ok(server.includes(`['/${name}', ['public/${name}', '${type}']]`));
  }
});

test('playback snapshot forwards actual audio data only when ready and not disposed',async()=>{
  const pending=deferred(),h=harness({prepare:()=>pending.promise});
  assert.equal(h.binding.getPlaybackSnapshot().status,'unavailable');
  const actual={status:'playing',index:0};h.candidate.getPlaybackSnapshot=()=>actual;
  await tick();pending.resolve(h.candidate);await h.binding.ready;
  assert.equal(h.binding.getPlaybackSnapshot(),actual);
  h.binding.dispose();assert.equal(h.binding.getPlaybackSnapshot().status,'unavailable');
});

test('late-night gain follows latest preparation/volume, preserves mute and cannot autoplay',async()=>{
  const pending=deferred(),h=harness({prepare:()=>pending.promise});
  h.binding.setListeningMode('late-night');h.volume.value='50';
  await tick();pending.resolve(h.candidate);await h.binding.ready;
  assert.equal(h.candidate.values.at(-1),.325);assert.equal(h.candidate.toggles,0);
  h.volume.value='0';h.volume.dispatchEvent(new Event('input'));
  assert.equal(h.candidate.values.at(-1),0);
  h.binding.setChristmasState(on);assert.equal(h.candidate.values.at(-1),0);
  h.binding.setListeningMode('normal');assert.equal(h.candidate.values.at(-1),0);
  h.volume.value='50';h.volume.dispatchEvent(new Event('input'));assert.equal(h.candidate.values.at(-1),.5);
  assert.throws(()=>h.binding.setListeningMode('unknown'));h.binding.dispose();
});
