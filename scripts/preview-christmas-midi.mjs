// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. New arrangements/performances. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/
// Review-only previews: no imports into the room, Worker or live sender.
// Underlying melodies: Pierpont (1857), traditional Welsh, Gruber (1818).
// No recordings, soundfonts or contemporary arrangements are used.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {createHash} from 'node:crypto';

const rate=48000;
const laidBack=process.argv[3]==='--laid-back';
const phrase=text=>text.trim().split(/\s+/).map(item=>{
  const [name,beats]=item.split(':');
  const match=/^([A-G])(#?)(\d)$/.exec(name);
  assert.ok(match&&Number(beats)>0);
  const note=12*(Number(match[3])+1)+({C:0,D:2,E:4,F:5,G:7,A:9,B:11})[match[1]]+(match[2]?1:0);
  return {note,beats:Number(beats)};
});
const jingleA=`E5:1 E5:1 E5:2 E5:1 E5:1 E5:2 E5:1 G5:1 C5:1 D5:1 E5:4
 F5:1 F5:1 F5:1 F5:1 F5:1 E5:1 E5:.5 E5:.5 E5:1 E5:1 D5:1 D5:1 E5:1 D5:2 G5:2`;
const jingleB=`E5:1 E5:1 E5:2 E5:1 E5:1 E5:2 E5:1 G5:1 C5:1 D5:1 E5:4
 F5:1 F5:1 F5:1 F5:1 F5:1 E5:1 E5:.5 E5:.5 E5:1 G5:1 G5:1 F5:1 D5:1 C5:4`;
const deck=`G5:.75 F5:.25 E5:.5 D5:.5 C5:.5 D5:.5 E5:.5 C5:.5
 D5:.25 E5:.25 F5:.25 D5:.25 E5:.75 D5:.25 C5:.5 B4:.5 C5:1
 G5:.75 F5:.25 E5:.5 D5:.5 C5:.5 D5:.5 E5:.5 C5:.5
 D5:.25 E5:.25 F5:.25 D5:.25 E5:.75 D5:.25 C5:.5 B4:.5 C5:1
 D5:.75 E5:.25 F5:.5 D5:.5 E5:.75 F5:.25 G5:.5 D5:.5
 E5:.25 F5:.25 G5:.5 A5:.25 B5:.25 C6:.5 B5:.5 A5:.5 G5:1
 G5:.75 F5:.25 E5:.5 D5:.5 C5:.5 D5:.5 E5:.5 C5:.5
 A5:.25 A5:.25 A5:.25 A5:.25 G5:.75 F5:.25 E5:.5 D5:.5 C5:1`;
const silent=`G4:1.5 A4:.5 G4:1 E4:3 G4:1.5 A4:.5 G4:1 E4:3
 D5:2 D5:1 B4:3 C5:2 C5:1 G4:3
 A4:2 A4:1 C5:1.5 B4:.5 A4:1 G4:1.5 A4:.5 G4:1 E4:3
 A4:2 A4:1 C5:1.5 B4:.5 A4:1 G4:1.5 A4:.5 G4:1 E4:3
 D5:2 D5:1 F5:1.5 D5:.5 B4:1 C5:3 E5:3
 C5:1 G4:1 E4:1 G4:1.5 F4:.5 D4:1 C4:6`;
const songs=[
 {id:'jingle-bells',title:'Jingle Bells',bpm:94,bar:4,program:10,melody:phrase(jingleA+' '+jingleB),
  chords:[0,0,0,0,5,0,7,7,0,0,0,0,5,0,7,0],
  source:'James Lord Pierpont, The One Horse Open Sleigh (1857)',url:'https://en.wikipedia.org/wiki/Jingle_Bells'},
 {id:'deck-the-halls',title:'Deck the Halls',bpm:104,bar:4,program:4,melody:phrase(deck+' '+deck),
  chords:[0,7,0,7,7,0,0,0,0,7,0,7,7,0,7,0],
  source:'Traditional Welsh Nos Galan melody; published by 1794',url:'https://en.wikipedia.org/wiki/Deck_the_Halls'},
 {id:'silent-night',title:'Silent Night',bpm:68,bar:3,program:8,melody:phrase(silent),
  chords:[0,0,0,0,7,7,0,0,5,5,0,0,5,5,0,0,7,7,0,0,0,7,0,0],
  source:'Franz Xaver Gruber (1818; died 1863)',url:'https://en.wikipedia.org/wiki/Silent_Night'},
];

function arrangement(song){
 const events=[];let beat=0;
 const add=(note,at,duration,voice,level,channel)=>events.push({note,at,duration,voice,level,channel});
 for(const item of song.melody){add(item.note-(laidBack&&song.id!=='silent-night'?12:0),beat,
   item.beats*(laidBack?.96:.9),'lead',laidBack?.10:.15,0);beat+=item.beats;}
 const beats=beat;
 for(let bar=0;bar<Math.ceil(beats/song.bar);bar++){
  const at=bar*song.bar,degree=song.chords[bar%song.chords.length],root=48+degree;
  const minor=[2,9].includes(degree);
  const chord=laidBack?[root,root+(minor?3:4),root+7,root+(degree===7||minor?10:11),root+14]:[root,root+4,root+7];
  chord.forEach((note,index)=>{
   add(note,at+.035*index,song.bar*.94,'pad',laidBack?.010:.019,2);
   add(note+(laidBack?0:12),at+(laidBack?.5:0)+.025*index,
     Math.min(1.6,song.bar*.7),'piano',laidBack?.022:.043,1);
   if(laidBack&&song.bar===4&&index>0)add(note,at+2.5+.018*index,.8,'piano',.012,1);
  });
  add(root-12,at,laidBack?1.4:Math.min(.85,song.bar),'bass',laidBack?.08:.105,3);
  if(song.bar===4)add(root-5,at+2,laidBack?1:.65,'bass',laidBack?.045:.07,3);
 }
 // A light 56:44 feel, not a hard triplet shuffle. Exported MIDI uses the
 // same note starts as the PCM preview; quarter-note melody anchors stay put.
 if(laidBack)for(const event of events){
  const whole=Math.floor(event.at),fraction=event.at-whole;
  event.at=whole+(fraction<.5?fraction*1.12:.56+(fraction-.5)*.88);
 }
 return {events,beats};
}
function render(song,plan){
 const secondsPerBeat=60/song.bpm,seconds=plan.beats*secondsPerBeat+1.6;
 assert.ok(seconds<120);
 const samples=new Float64Array(Math.ceil(seconds*rate));
 for(const event of plan.events){
  const at=Math.round(event.at*secondsPerBeat*rate),length=event.duration*secondsPerBeat;
  const release=event.voice==='pad'?.35:.18,frequency=440*2**((event.note-69)/12);
  for(let i=0,n=Math.ceil((length+release)*rate);i<n&&at+i<samples.length;i++){
   const t=i/rate,p=2*Math.PI*frequency*t;
   const attack=laidBack?(event.voice==='pad'?.45:event.voice==='bass'?.035:.065)
     :event.voice==='pad'?.25:event.voice==='bass'?.012:.006;
   const envelope=Math.min(1,t/attack)*Math.min(1,Math.max(0,(length+release-t)/release));
   let wave;
   if(event.voice==='pad')wave=(Math.sin(p)+.16*Math.sin(p*2)+.18*Math.sin(p+Math.sin(t*3)*.035))*.62;
   else if(event.voice==='bass')wave=(Math.sin(p)+.22*Math.sin(2*p))*Math.exp(-t*3);
   else if(event.voice==='piano')wave=Math.sin(p+(laidBack?.42:1.2)*Math.sin(p*2)*Math.exp(-t*4))*Math.exp(-t*(laidBack?1.25:2));
   else if(laidBack)wave=(Math.sin(p+.32*Math.sin(p*2)*Math.exp(-t*2))
     +.09*Math.sin(p*2))*Math.exp(-t*.85)*(1+.018*Math.sin(t*2*Math.PI*3.1));
   else if(song.program===10||song.program===8)wave=(Math.sin(p)+.26*Math.sin(2*p)*Math.exp(-t*3)+.06*Math.sin(4*p))*Math.exp(-t*1.7);
   else wave=Math.sin(p+1.4*Math.sin(p*2)*Math.exp(-t*3))*Math.exp(-t*1.8);
   samples[at+i]+=wave*envelope*event.level;
  }
 }
 let filtered=0,peak=0,square=0;
 const alpha=1-Math.exp(-2*Math.PI*(laidBack?1800:4200)/rate),pcm=new Int16Array(samples.length);
 for(let i=0;i<samples.length;i++){
  filtered+=alpha*(samples[i]-filtered);
  const fade=Math.min(1,i/(rate*.025),(samples.length-1-i)/(rate*.35));
  const value=filtered*fade;assert.ok(Number.isFinite(value)&&Math.abs(value)<.8);
  peak=Math.max(peak,Math.abs(value));square+=value*value;pcm[i]=Math.round(value*32767);
 }
 const wav=Buffer.alloc(44+pcm.length*2);
 wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
 wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
 wav.writeUInt32LE(rate,24);wav.writeUInt32LE(rate*2,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);
 wav.write('data',36);wav.writeUInt32LE(pcm.length*2,40);
 for(let i=0;i<pcm.length;i++)wav.writeInt16LE(pcm[i],44+i*2);
 assert.ok(peak>.02&&Math.sqrt(square/pcm.length)>.005);
 return {wav,seconds:pcm.length/rate,peak,rms:Math.sqrt(square/pcm.length)};
}
function variable(value){
 assert.ok(Number.isSafeInteger(value)&&value>=0&&value<0x10000000);
 const bytes=[value&127];while((value>>>=7)>0)bytes.unshift((value&127)|128);
 return bytes;
}
function midi(song,plan){
 const ticks=480,tempo=Math.round(60000000/song.bpm),events=[
  {at:0,bytes:[0xff,0x51,3,(tempo>>16)&255,(tempo>>8)&255,tempo&255]},
  ...[song.program,4,48,32].map((program,channel)=>({at:0,bytes:[0xc0+channel,program]})),
 ];
 for(const event of plan.events){
  events.push({at:Math.round(event.at*ticks),bytes:[0x90+event.channel,event.note,Math.round(event.level*430)]});
  events.push({at:Math.round((event.at+event.duration)*ticks),bytes:[0x80+event.channel,event.note,0]});
 }
 events.sort((a,b)=>a.at-b.at);let previous=0;const data=[];
 for(const event of events){data.push(...variable(event.at-previous),...event.bytes);previous=event.at;}
 data.push(0,0xff,0x2f,0);
 const header=Buffer.from('4d546864000000060000000101e0','hex'),track=Buffer.alloc(8);
 track.write('MTrk');track.writeUInt32BE(data.length,4);
 return Buffer.concat([header,track,Buffer.from(data)]);
}

assert.ok(process.argv.length===3||process.argv.length===4&&laidBack,
 'Provide one NEW private preview directory [--laid-back]');
const root=resolve(process.argv[2]);await mkdir(root,{mode:0o700});
const tracks=[];
const reviewSongs=laidBack?songs.map(song=>({...song,program:4,
 bpm:({'jingle-bells':70,'deck-the-halls':78,'silent-night':58})[song.id],
 chords:song.id==='jingle-bells'?[0,9,2,7,5,0,2,7,0,9,2,7,5,2,7,0]:song.chords})):songs;
for(const song of reviewSongs){
 const plan=arrangement(song),{wav,...metrics}=render(song,plan),mid=midi(song,plan);
 const wavFile=song.id+'.wav',midiFile=song.id+'.mid';
 await writeFile(join(root,wavFile),wav,{flag:'wx',mode:0o600});
 await writeFile(join(root,midiFile),mid,{flag:'wx',mode:0o600});
 tracks.push({title:song.title,wav:wavFile,midi:midiFile,bpm:song.bpm,...metrics,
  source:song.source,source_url:song.url,sha256:createHash('sha256').update(wav).digest('hex')});
 console.log(JSON.stringify({phase:'preview-rendered',title:song.title,...metrics}));
}
await writeFile(join(root,'previews.json'),JSON.stringify({tracks,style:laidBack?'Laid-back warm electric piano, jazz harmony, light swing':'Initial bright MIDI sketches',listener_accepted:false,
 room_integrated:false,live_deployment:false,synthesis:'Original GM-inspired oscillator instruments, no samples or recordings',
 rights:'Historical public-domain melodies; new original arrangements and performances, GPL-3.0-or-later',
 attribution:'Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'},null,2),{flag:'wx',mode:0o600});
console.log(JSON.stringify({directory:root,tracks:tracks.length,live_deployment:false}));
