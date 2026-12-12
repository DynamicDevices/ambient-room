// SPDX-License-Identifier: GPL-3.0-or-later
// Original composition and recording, copyright (C) 2026 Alex J Lennon.
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
export const everydayTrack=Object.freeze({id:'after-the-workbench',title:'After the Workbench',
  rate:48000,channels:2,frames:2656000,bytes:10624044,bpm:72,
  sha256:'9736d2f2b7be6554150bb73110975cfecdefb2c19f5e118d8598cb9ada1949e4'});

// Decode only the exact accepted PCM recording, not an approximate arrangement.
// Called in a worker; no AudioContext, autoplay, normalization or resampling.
export async function decodeEverydayPcm(bytes){
  const track=everydayTrack;
  if(!(bytes instanceof ArrayBuffer)||bytes.byteLength!==track.bytes)throw new Error('Invalid everyday WAV size');
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
  if(digest!==track.sha256)throw new Error('Everyday WAV digest mismatch');
  const view=new DataView(bytes),text=(at,length)=>String.fromCharCode(...new Uint8Array(bytes,at,length));
  if(text(0,4)!=='RIFF'||text(8,8)!=='WAVEfmt '||text(36,4)!=='data'
    ||view.getUint32(4,true)!==bytes.byteLength-8||view.getUint32(16,true)!==16
    ||view.getUint16(20,true)!==1||view.getUint16(22,true)!==2
    ||view.getUint32(24,true)!==track.rate||view.getUint32(28,true)!==track.rate*4
    ||view.getUint16(32,true)!==4||view.getUint16(34,true)!==16
    ||view.getUint32(40,true)!==track.frames*4)throw new Error('Invalid everyday PCM format');
  const samples=new Int16Array(track.frames*2);
  for(let i=0;i<samples.length;i++)samples[i]=view.getInt16(44+i*2,true);
  return samples;
}
