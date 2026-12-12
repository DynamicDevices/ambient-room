// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.

// A local viewing preference, not an observed device or an MQTT command.
export function bindChairVisibility(chair, control, invalidateShadows) {
  chair.visible = false;
  control.value = 'off';
  control.onchange = () => {
    chair.visible = control.value === 'on';
    invalidateShadows();
  };
}

const VIEW_PROFILES=Object.freeze({
  normal:Object.freeze({exposureMultiplier:1,audioGain:1}),
  'late-night':Object.freeze({exposureMultiplier:.73,audioGain:.65}),
});
export function roomViewingProfile(name){
  if(typeof name!=='string'||!Object.hasOwn(VIEW_PROFILES,name))throw new TypeError('Supported viewing profile required');
  return VIEW_PROFILES[name];
}

// Rendering/listening preference only. No room observation or device commands.
export function bindRoomViewingProfile({renderer,control,music,enabled=true}){
  if(!renderer||!Number.isFinite(renderer.toneMappingExposure)||renderer.toneMappingExposure<=0||!control||typeof music?.setListeningMode!=='function'||typeof enabled!=='boolean')throw new TypeError('Viewing controls required');
  const exposure=renderer.toneMappingExposure;
  let disposed=false;
  control.value='normal';control.disabled=!enabled;
  function apply(){
    if(disposed||!enabled)return;
    const profile=roomViewingProfile(control.value);
    renderer.toneMappingExposure=exposure*profile.exposureMultiplier;
    music.setListeningMode(control.value);
  }
  control.addEventListener('change',apply);
  return {dispose(){if(disposed)return;disposed=true;control.removeEventListener('change',apply);}};
}
