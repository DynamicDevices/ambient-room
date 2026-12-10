// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {createPreviewState,setPreviewValue} from './room-state.js';

// Artistic capture lighting, not a claim about other real household lights.
// The tall lamp alone follows live telemetry in this first broadcast twin.
export function lampCaptureState(){
  return setPreviewValue(createPreviewState(),'lights.ceiling','off');
}

export function lampCaptureProfile(preview=false){
  if(typeof preview!=='boolean')throw new TypeError('Boolean preview required');
  return {width:preview?1280:2560,height:preview?720:1440,
    faceSize:preview?128:1024,exposure:1.05};
}
