// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import {prepareSeasonalSoundtrack} from './room-seasonal-audio.js';
import {playerSnapshot} from './room-player-display.js';
import {roomViewingProfile} from './room-view-options.js';

// Prepare before enabling the button, so toggle() resumes Web Audio directly
// from a user click rather than after an asynchronous worker/activation gap.
export function bindRoomMusic({button,volume,status,enabled=true,prepare=prepareSeasonalSoundtrack}={}) {
  if(!button||!volume||!status||typeof enabled!=='boolean'||typeof prepare!=='function')throw new TypeError('Room music controls required');
  const abort=new AbortController();
  let soundtrack=null,disposed=false,requested={value:'unknown',fresh:false},listeningMode='normal';
  button.disabled=true;
  function describe() {
    status.textContent=soundtrack.playing?`${soundtrack.description}. Locally in this browser—not part of a broadcast.`
      :'Sound paused. Browser playback only—not part of a broadcast.';
    if(listeningMode==='late-night')status.textContent+=' Late-night mix: 65% of the volume setting.';
  }
  async function toggle() {
    if(disposed||button.disabled||!soundtrack)return;
    button.disabled=true;
    try {
      const playing=await soundtrack.toggle();
      if(disposed)return;
      button.setAttribute('aria-pressed',String(playing));
      button.textContent=playing?'Pause the tune Ⅱ':'Play the tune ♫';describe();
    }catch(error){if(!disposed)status.textContent=`Sound could not start: ${error.message}`;}
    finally{if(!disposed)button.disabled=false;}
  }
  function setVolume() {
    if(disposed||!soundtrack)return;
    try{soundtrack.setVolume(Number(volume.value)/100*roomViewingProfile(listeningMode).audioGain);}
    catch(error){status.textContent=`Volume could not change: ${error.message}`;}
  }
  button.addEventListener('click',toggle);volume.addEventListener('input',setVolume);
  if(enabled)status.textContent='Preparing the original everyday and Christmas tunes. Sound is off.';
  else status.textContent='Sound is disabled for offline capture.';
  const ready=enabled?Promise.resolve().then(()=>prepare({signal:abort.signal})).then(async candidate=>{
    if(disposed){await candidate.dispose();return false;}
    try {
      candidate.setVolume(Number(volume.value)/100*roomViewingProfile(listeningMode).audioGain);candidate.setChristmasState(requested);
    }catch(error){await candidate.dispose();throw error;}
    soundtrack=candidate;button.disabled=false;
    status.textContent='Sound is off. Browser playback only—not part of a broadcast.';
    return true;
  }).catch(error=>{
    if(!disposed)status.textContent=`Music could not prepare: ${error.message}. Reload to retry; the room remains available.`;
    return false;
  }):Promise.resolve(false);
  return {
    ready,
    setListeningMode(mode){
      roomViewingProfile(mode);
      if(disposed)return;
      listeningMode=mode;setVolume();if(soundtrack)describe();
    },
    getPlaybackSnapshot(){
      return !disposed&&soundtrack?.getPlaybackSnapshot?soundtrack.getPlaybackSnapshot():
        playerSnapshot({playlist:[],positionSeconds:null,known:false});
    },
    setChristmasState({value='unknown',fresh=false}={}) {
      if(disposed)return;
      if(!['on','off','unknown','unavailable'].includes(value)||typeof fresh!=='boolean')throw new TypeError('Validated Christmas state required');
      requested={value,fresh};
      if(soundtrack)try{soundtrack.setChristmasState(requested);if(soundtrack.playing)describe();}
      catch(error){status.textContent=`Music could not change: ${error.message}`;}
    },
    dispose() {
      if(disposed)return;
      disposed=true;abort.abort();button.disabled=true;
      button.removeEventListener('click',toggle);volume.removeEventListener('input',setVolume);
      return soundtrack?.dispose();
    }
  };
}
