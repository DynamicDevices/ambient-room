// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Original artwork. No copied player assets, embeds or invented audio levels.

function finite(value,name){
  if(typeof value!=='number'||!Number.isFinite(value))throw new TypeError(`${name} must be finite`);
  return value;
}

// Supply the actual rendered playlist and its playback position, not wall time
// or a list of selections whose recordings have not been made. Position is in
// seconds since the first sample of this playlist. A paused clock stays paused.
export function playerSnapshot({playlist,positionSeconds,playing=false,known=true,loop=true,levels=null,transitionTitle=null}={}){
  if(!Array.isArray(playlist)||typeof playing!=='boolean'||typeof known!=='boolean'||typeof loop!=='boolean')throw new TypeError('Validated playback state required');
  if(transitionTitle!==null&&(typeof transitionTitle!=='string'||!transitionTitle.trim()||/[\x00-\x1f\x7f]/.test(transitionTitle)))throw new TypeError('Plain transition track title required');
  const tracks=playlist.map(track=>{
    if(!track||typeof track.id!=='string'||!track.id||typeof track.title!=='string'||!track.title.trim()||/[\x00-\x1f\x7f]/.test(track.title))throw new TypeError('Track identity and plain title required');
    if(finite(track.durationSeconds,'Track duration')<=0)throw new TypeError('Positive track duration required');
    return {id:track.id,title:track.title,durationSeconds:track.durationSeconds};
  });
  if(new Set(tracks.map(track=>track.id)).size!==tracks.length)throw new TypeError('Unique track IDs required');
  const duration=tracks.reduce((sum,track)=>sum+track.durationSeconds,0);
  finite(duration,'Playlist duration');
  if(positionSeconds!==null&&positionSeconds!==undefined&&finite(positionSeconds,'Playback position')<0)throw new TypeError('Nonnegative playback position required');
  if(levels!==null&&(!Array.isArray(levels)||levels.some(value=>finite(value,'Measured audio level')<0||value>1)))throw new TypeError('Normalised measured audio levels required');
  const available=known&&tracks.length>0&&positionSeconds!==null&&positionSeconds!==undefined;
  const ended=available&&!loop&&positionSeconds>=duration;
  const position=available?(loop?positionSeconds%duration:Math.min(positionSeconds,duration)):null;
  let index=null,elapsed=null;
  if(available){
    let start=0;
    for(let i=0;i<tracks.length;i++){
      if(position<start+tracks[i].durationSeconds||i===tracks.length-1){index=i;elapsed=position-start;break;}
      start+=tracks[i].durationSeconds;
    }
  }
  const active=available&&playing&&!ended;
  return {tracks,index,elapsedSeconds:elapsed,playing:active,
    status:!available?'unavailable':ended?'ended':active?'playing':'paused',
    transitionTitle:active?transitionTitle:null,
    // Missing measurement is distinct from measured silence. Neither animates.
    levels:active&&levels!==null?[...levels]:null};
}

export function playbackTime(seconds){
  if(seconds===null)return '--:--';
  const total=Math.max(0,Math.floor(finite(seconds,'Playback time')));
  return `${Math.floor(total/60)}:${String(total%60).padStart(2,'0')}`;
}

// Accept rendered-audio metadata, not URLs, markup or arbitrary monitor content.
// Keep the producer's integer-clock-selected index instead of recomputing a
// track boundary from a sum of fractional durations.
export function validatedPlayerSnapshot(value){
  if(!value||typeof value!=='object'||Array.isArray(value)||!['playing','paused','ended','unavailable'].includes(value.status)||typeof value.playing!=='boolean')throw new TypeError('Rendered playback snapshot required');
  const checked=playerSnapshot({playlist:value.tracks,positionSeconds:null,
    levels:value.levels,transitionTitle:value.transitionTitle??null});
  const {index,elapsedSeconds,status,playing}=value;
  if(status==='unavailable'){
    if(index!==null||elapsedSeconds!==null||playing||value.levels!==null||value.transitionTitle!=null)throw new TypeError('Unavailable playback cannot show a clock');
  }else{
    if(!Number.isInteger(index)||index<0||index>=checked.tracks.length||typeof elapsedSeconds!=='number'||!Number.isFinite(elapsedSeconds)||elapsedSeconds<0||elapsedSeconds>checked.tracks[index].durationSeconds||playing!==(status==='playing'))throw new TypeError('Consistent playback clock required');
    if(status==='ended'&&(index!==checked.tracks.length-1||elapsedSeconds!==checked.tracks[index].durationSeconds))throw new TypeError('Exact ended playback required');
    if(!playing&&(value.levels!==null||value.transitionTitle!=null))throw new TypeError('Stopped playback cannot show active levels or a fade');
  }
  return {tracks:checked.tracks,index,elapsedSeconds,status,playing,
    levels:value.levels===null?null:[...value.levels],transitionTitle:value.transitionTitle??null};
}

// Draw into an existing monitor texture. The caller owns texture invalidation
// and its audio clock/analyser; this renderer creates no timers or audio nodes.
export function drawRoomPlayer(context,snapshot,{cheerlightsColor=null}={}){
  if(cheerlightsColor!==null&&(typeof cheerlightsColor!=='string'||!/^#[0-9a-f]{6}$/i.test(cheerlightsColor)))throw new TypeError('Validated CheerLights colour required');
  const {tracks,index,elapsedSeconds,status,levels,transitionTitle}=snapshot;
  const track=index===null?null:tracks[index];
  function rect(x,y,w,h,colour){context.fillStyle=colour;context.fillRect(x,y,w,h);}
  function text(value,x,y,size,colour,maxWidth=570){context.fillStyle=colour;context.font=`${size}px monospace`;context.fillText(value,x,y,maxWidth);}
  function bevel(x,y,w,h,inset=false){
    rect(x,y,w,h,'#4e505f');
    const light=inset?'#242633':'#92939c',dark=inset?'#858691':'#20222f';
    rect(x,y,w,2,light);rect(x,y,2,h,light);rect(x,y+h-2,w,2,dark);rect(x+w-2,y,2,h,dark);
  }
  function well(x,y,w,h){bevel(x,y,w,h,true);rect(x+3,y+3,w-6,h-6,'#0c1919');}
  // Original stacked hi-fi panels, not a copied skin. Artwork stays readable
  // as a small in-world monitor rather than relying on large web-page text.
  rect(0,0,640,360,'#161c25');
  bevel(12,10,616,161);bevel(12,179,616,151);
  rect(18,16,604,18,'#323445');
  text(transitionTitle?`MIXING WITH: ${transitionTitle}`:'AMBIENT ROOM / SOFT SIGNAL',28,30,13,'#c7c8c8',557);
  // No colour supplied means an unlit neutral indicator, not invented live hue.
  rect(600,22,10,6,cheerlightsColor??'#5a626b');
  well(24,43,188,77);well(221,43,395,39);
  text(playbackTime(elapsedSeconds),35,85,35,'#b5d59a',165);
  text(transitionTitle?'CROSSFADING':status.toUpperCase(),37,109,12,'#719a8e',165);
  text(track?.title??'NO PLAYBACK CLOCK',233,69,18,'#a5cfbb',369);
  text(`${playbackTime(elapsedSeconds)} / ${playbackTime(track?.durationSeconds??null)}`,228,101,12,'#b6bac1',200);
  text('PCM / LOCAL',503,101,12,'#8eaaa5',108);
  // Transport shapes are read-only artwork; this does not add remote controls.
  for(const [i,label] of ['|<','>', 'II','[]','>|'].entries()){
    bevel(26+i*37,133,33,25);text(label,32+i*37,150,15,'#d0d0c7',25);
  }
  well(221,111,395,48);
  const bars=levels?.length?levels:null,columns=24;
  for(let col=0;col<columns;col++){
    // Aggregate supplied frequency bins into fixed visible columns, without
    // inventing motion or allowing huge arrays to change layout geometry.
    const start=bars?Math.floor(col*bars.length/columns):0;
    const end=bars?Math.max(start+1,Math.floor((col+1)*bars.length/columns)):0;
    let value=0;
    for(let i=start;i<end;i++)value=Math.max(value,bars[i]??0);
    for(let row=0;row<8;row++){
      const lit=bars!==null&&row<Math.ceil(value*8);
      rect(229+col*15.8,151-row*4.4,11,3,lit?(row>5?'#b4b485':'#79a994'):'#1c3533');
    }
  }
  rect(18,185,604,18,'#323445');
  text('PLAYLIST',28,199,13,'#c7c8c8');
  text(`${tracks.length} TRACK${tracks.length===1?'':'S'}`,493,199,12,'#919fa4',119);
  well(24,211,592,104);
  const first=index===null?0:Math.max(0,Math.min(index-1,tracks.length-4));
  if(!tracks.length)text('No audio playlist available',38,240,15,'#719a8e');
  tracks.slice(first,first+4).forEach((entry,row)=>{
    const selected=first+row===index;
    if(selected)rect(29,217+row*23,580,22,'#224542');
    text(`${selected?'>':' '} ${String(first+row+1).padStart(2,'0')}  ${entry.title}`,35,233+row*23,15,selected?'#c4ddba':'#83aa9b',488);
    text(playbackTime(entry.durationSeconds),553,233+row*23,13,'#88a99a',52);
  });
  // Very light scanlines, fixed in place and deterministic for offline capture.
  for(let y=214;y<313;y+=4)rect(28,y,582,1,'#0c19191a');
  text('h/t Hans Scharler / CheerLights Live',22,348,12,'#7c9791');
}
