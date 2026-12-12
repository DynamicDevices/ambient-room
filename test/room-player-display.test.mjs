// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {playerSnapshot,playbackTime,drawRoomPlayer,validatedPlayerSnapshot} from '../public/room-player-display.js';

const playlist=[{id:'one',title:'Original first tune',durationSeconds:10},
  {id:'two',title:'Original second tune',durationSeconds:20}];
const state=options=>playerSnapshot({playlist,positionSeconds:0,playing:true,...options});

test('now playing follows exact audio positions, boundaries and loop wrap',()=>{
  assert.equal(state({positionSeconds:9.999}).index,0);
  assert.equal(state({positionSeconds:10}).index,1);
  assert.equal(state({positionSeconds:10}).elapsedSeconds,0);
  assert.equal(state({positionSeconds:29.5}).elapsedSeconds,19.5);
  assert.equal(state({positionSeconds:30}).index,0);
  assert.equal(state({positionSeconds:61}).elapsedSeconds,1);
});

test('paused, ended and unknown clocks are not presented as live playback',()=>{
  const paused=state({positionSeconds:17,playing:false,levels:[.8]});
  assert.equal(paused.status,'paused');assert.equal(paused.elapsedSeconds,7);assert.equal(paused.levels,null);
  const ended=state({positionSeconds:31,loop:false});
  assert.equal(ended.status,'ended');assert.equal(ended.elapsedSeconds,20);assert.equal(ended.playing,false);
  for(const options of [{known:false},{positionSeconds:null},{positionSeconds:undefined},{playlist:[]}]){
    const value=state(options);assert.equal(value.status,'unavailable');assert.equal(value.index,null);assert.equal(value.levels,null);
  }
});

test('EQ uses actual supplied measurements, distinguishes silence from missing data and owns copies',()=>{
  const levels=[0,.1,.8,1],value=state({levels});
  assert.deepEqual(value.levels,levels);levels[0]=1;assert.equal(value.levels[0],0);
  assert.deepEqual(state({levels:[0,0]}).levels,[0,0]);assert.equal(state().levels,null);
  const copied=state();copied.tracks[0].title='Changed';assert.equal(playlist[0].title,'Original first tune');
});

test('malformed clocks, track metadata and measurements fail instead of inventing progress',()=>{
  for(const positionSeconds of [-1,NaN,Infinity,'10'])assert.throws(()=>state({positionSeconds}));
  for(const levels of [[NaN],[-.1],[1.01],['.2'],{}])assert.throws(()=>state({levels}));
  for(const tracks of [[{id:'bad',title:'Bad',durationSeconds:0}],[...playlist,playlist[0]],
    [{id:'bad',title:'Bad\ntrack',durationSeconds:1}]])assert.throws(()=>state({playlist:tracks}));
});

function canvas(){
  const calls=[];
  const context={fillRect:(...args)=>calls.push(['rect',...args]),strokeRect:()=>{},fillText:(...args)=>calls.push(['text',...args])};
  return {calls,context};
}

test('original display renders actual selection, time, measured EQ and visible Hans credit',()=>{
  const {context,calls}=canvas();drawRoomPlayer(context,state({positionSeconds:12,levels:[0,.5]}));
  const text=calls.filter(row=>row[0]==='text').map(row=>row[1]);
  assert.ok(text.includes('> 02  Original second tune'));assert.ok(text.includes('0:02 / 0:20'));
  assert.ok(text.includes('PLAYING'));assert.ok(text.some(line=>line.includes('h/t Hans Scharler')));
  assert.ok(calls.some(row=>row[0]==='rect'&&row[1]===12&&row[2]===10));
  assert.ok(calls.some(row=>row[0]==='rect'&&row[1]===29&&row[2]===240));
});

test('missing audio renders no invented now-playing title or moving EQ',()=>{
  const {context,calls}=canvas();drawRoomPlayer(context,state({known:false}));
  assert.ok(calls.some(row=>row[0]==='text'&&row[1]==='UNAVAILABLE'));
  assert.ok(!calls.some(row=>row[0]==='text'&&/^> \d{2} /.test(row[1])));
  assert.equal(playbackTime(null),'--:--');assert.equal(playbackTime(70.9),'1:10');
});

test('colour accent is optional validated input, never a fabricated live colour',()=>{
  const {context,calls}=canvas();
  drawRoomPlayer(context,state(),{cheerlightsColor:'#aabbcc'});
  assert.ok(calls.some(row=>row[0]==='rect'&&row[1]===600&&row[2]===22));
  assert.throws(()=>drawRoomPlayer(context,state(),{cheerlightsColor:'red'}));
  assert.throws(()=>drawRoomPlayer(context,state(),{cheerlightsColor:{}}));
});

test('EQ pixels respond only to supplied levels and return to unlit when paused',()=>{
  const render=options=>{
    const {context,calls}=canvas();
    Object.defineProperty(context,'fillStyle',{set(value){calls.push(['colour',value]);}});
    drawRoomPlayer(context,state(options));return calls;
  };
  assert.ok(render({levels:[.5]}).some(row=>row[0]==='colour'&&row[1]==='#79a994'));
  for(const options of [{},{levels:[0]},{levels:[1],playing:false}]){
    assert.ok(!render(options).some(row=>row[0]==='colour'&&row[1]==='#79a994'));
  }
});

test('crossfade caption names the actual outgoing score without inventing level data',()=>{
  const snapshot=state({transitionTitle:'Original outgoing tune'}),{context,calls}=canvas();
  drawRoomPlayer(context,snapshot);
  assert.ok(calls.some(row=>row[0]==='text'&&row[1]==='CROSSFADING'));
  assert.ok(calls.some(row=>row[0]==='text'&&row[1]==='MIXING WITH: Original outgoing tune'));
  assert.equal(snapshot.levels,null);
  for(const options of [{playing:false},{known:false},{loop:false,positionSeconds:31}]){
    assert.equal(state({...options,transitionTitle:'Original outgoing tune'}).transitionTitle,null);
  }
  for(const transitionTitle of ['',12,'Unsafe\nlabel'])assert.throws(()=>state({transitionTitle}));
});

test('native snapshots preserve the exact producer-selected boundary and own safe copies',()=>{
  const native={tracks:[{id:'one',title:'First',durationSeconds:1/3},{id:'two',title:'Second',durationSeconds:1/3}],index:1,elapsedSeconds:0,playing:true,status:'playing',levels:null,transitionTitle:null,samplePosition:16000,mix:[]};
  const checked=validatedPlayerSnapshot(native);assert.equal(checked.index,1);assert.equal(checked.elapsedSeconds,0);
  assert.equal(checked.samplePosition,undefined);native.tracks[0].title='Changed';assert.equal(checked.tracks[0].title,'First');
  for(const options of [{index:2},{index:true},{elapsedSeconds:-1},{elapsedSeconds:Infinity},{playing:false},{levels:['.5']},{status:'html'},{tracks:[{id:'a',title:'Bad\ntrack',durationSeconds:1}]}]){
    assert.throws(()=>validatedPlayerSnapshot({...native,...options}));
  }
  assert.deepEqual(validatedPlayerSnapshot(state({known:false})),state({known:false}));
  assert.throws(()=>validatedPlayerSnapshot({...state({playing:false}),levels:[1]}));
  assert.throws(()=>validatedPlayerSnapshot({...state({known:false}),index:0}));
});
