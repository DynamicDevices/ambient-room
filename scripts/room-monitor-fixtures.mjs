// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Fixed synthetic capture contexts, never home observations or commands.
import {lightInteractionCases} from './room-light-fixtures.mjs';
import {withWardrobeFixture} from './room-wardrobe-fixture.mjs';

export function monitorFixture(profile='baseline',{wardrobePose=null}={}){
  const profiles={baseline:{mode:'pets',seconds:0,mask:0},
    lit:{mode:'pets',seconds:4,mask:15},
    race:{mode:'race',seconds:9.75,mask:10}};
  if(typeof profile!=='string'||!Object.hasOwn(profiles,profile))throw new TypeError('Known monitor fixture required');
  const {mode,seconds,mask}=profiles[profile];
  const row=lightInteractionCases(mode,seconds).rows.find(row=>row.mask===mask);
  const values=row.values.map(record=>record.channel==='monitors.soldering'?{...record,value:'music'}:record);
  return {profile,seconds,values:withWardrobeFixture(values,wardrobePose)};
}
