// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {open,mkdir,writeFile} from 'node:fs/promises';
import {constants} from 'node:fs';
import {resolve,dirname,join,basename} from 'node:path';
import {pathToFileURL} from 'node:url';
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');

export function readPcmWave(bytes){
  assert.ok(Buffer.isBuffer(bytes)&&bytes.length>=44,'PCM WAV bytes required');
  assert.equal(bytes.toString('ascii',0,4),'RIFF');assert.equal(bytes.toString('ascii',8,12),'WAVE');
  assert.equal(bytes.readUInt32LE(4),bytes.length-8,'RIFF length mismatch');
  let format,data;
  for(let offset=12;offset<bytes.length;){
    assert.ok(offset+8<=bytes.length,'Incomplete chunk header');
    const type=bytes.toString('ascii',offset,offset+4),size=bytes.readUInt32LE(offset+4),start=offset+8;
    assert.ok(start+size<=bytes.length,'Incomplete WAV chunk');
    if(type==='fmt '){assert.ok(!format&&size>=16,'Unique PCM format required');format=bytes.subarray(start,start+size);}
    if(type==='data'){assert.equal(data,undefined,'Unique PCM data required');data=bytes.subarray(start,start+size);}
    offset=start+size+(size%2);assert.ok(offset<=bytes.length,'Missing chunk padding');
  }
  assert.ok(format&&data&&data.length>0&&data.length%2===0,'Nonempty aligned PCM required');
  assert.equal(format.readUInt16LE(0),1,'Uncompressed PCM only');assert.equal(format.readUInt16LE(2),1,'Mono only');
  assert.equal(format.readUInt32LE(4),48000,'48kHz only');assert.equal(format.readUInt32LE(8),96000);
  assert.equal(format.readUInt16LE(12),2);assert.equal(format.readUInt16LE(14),16);
  return data;
}

export function assemblePlaylist(tracks){
  assert.ok(Array.isArray(tracks)&&tracks.length>0,'Rendered tracks required');
  const chunks=[],metadata=[],ids=new Set();let frames=0,peak=0,clippedSamples=0;
  for(const track of tracks){
    assert.ok(typeof track.id==='string'&&track.id&&!ids.has(track.id),'Unique track ID required');ids.add(track.id);
    assert.ok(typeof track.title==='string'&&track.title.trim(),'Track title required');
    const pcm=readPcmWave(track.wav),count=pcm.length/2;
    metadata.push({id:track.id,title:track.title,startFrame:frames,frames:count,
      durationSeconds:count/48000,sourceWavSha256:hash(track.wav),pcmSha256:hash(pcm)});
    frames+=count;assert.ok(Number.isSafeInteger(frames)&&frames*2<=0xffffffff-36,'RIFF size exceeded');
    for(let i=0;i<pcm.length;i+=2){const sample=pcm.readInt16LE(i);peak=Math.max(peak,Math.abs(sample));if(sample===-32768||sample===32767)clippedSamples++;}
    chunks.push(pcm);
  }
  const header=Buffer.alloc(44);header.write('RIFF');header.writeUInt32LE(36+frames*2,4);header.write('WAVEfmt ',8);
  header.writeUInt32LE(16,16);header.writeUInt16LE(1,20);header.writeUInt16LE(1,22);header.writeUInt32LE(48000,24);
  header.writeUInt32LE(96000,28);header.writeUInt16LE(2,32);header.writeUInt16LE(16,34);header.write('data',36);header.writeUInt32LE(frames*2,40);
  const wav=Buffer.concat([header,...chunks]);
  const joins=chunks.map((chunk,i)=>{
    const next=chunks[(i+1)%chunks.length];
    return {from:metadata[i].id,to:metadata[(i+1)%chunks.length].id,
      lastSample:chunk.readInt16LE(chunk.length-2),firstSample:next.readInt16LE(0),
      step:Math.abs(chunk.readInt16LE(chunk.length-2)-next.readInt16LE(0))};
  });
  return {wav,manifest:{schema:1,sampleRate:48000,channels:1,frames,durationSeconds:frames/48000,
    tracks:metadata,joins,samplePeak:peak/32768,clippedSamples,wavSha256:hash(wav),
    processing:'PCM samples concatenated unchanged. No resampling, gain, crossfade or new arrangement.',
    attribution:'Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.',
    license:'GPL-3.0-or-later',liveDeployment:false}};
}

async function regularBytes(path){
  const file=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW);
  try{assert.ok((await file.stat()).isFile(),'Regular source file required');return await file.readFile();}finally{await file.close();}
}

if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  assert.equal(process.argv.length,4,'Provide reviewed previews.json and a new private output directory');
  const input=resolve(process.argv[2]),output=resolve(process.argv[3]),reviewBytes=await regularBytes(input),review=JSON.parse(reviewBytes),tracks=[];
  assert.ok(Array.isArray(review.tracks));
  for(const track of review.tracks){
    assert.ok(typeof track.wav==='string'&&basename(track.wav)===track.wav&&track.wav.endsWith('.wav'),'Local WAV basename required');
    const wav=await regularBytes(join(dirname(input),track.wav));assert.equal(hash(wav),track.sha256,'Reviewed WAV changed');
    tracks.push({id:track.wav.slice(0,-4),title:track.title,wav});
  }
  const prepared=assemblePlaylist(tracks);
  prepared.manifest.sourceManifestSha256=hash(reviewBytes);
  prepared.manifest.sources=review.tracks.map(track=>({title:track.title,source:track.source,sourceUrl:track.source_url}));
  await mkdir(output,{mode:0o700});
  await writeFile(join(output,'playlist.wav'),prepared.wav,{flag:'wx',mode:0o600});
  await writeFile(join(output,'playlist.json'),JSON.stringify(prepared.manifest,null,2),{flag:'wx',mode:0o600});
  console.log(JSON.stringify({directory:output,tracks:tracks.length,frames:prepared.manifest.frames,
    durationSeconds:prepared.manifest.durationSeconds,samplePeak:prepared.manifest.samplePeak,
    clippedSamples:prepared.manifest.clippedSamples,maxJoinStep:Math.max(...prepared.manifest.joins.map(join=>join.step)),liveDeployment:false}));
}
