// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Original synthetic examples, never observed household state.
import {roomSource} from '../public/room-contract.js';

export function originalRoomFixture(mode){
  if(!['pets','race'].includes(mode))throw Error('Known synthetic fixture required');
  const values={
    'lights.tall':'on','lights.small':'on','lights.soldering':'on','lights.ceiling':'on',
    'monitors.working':'code','monitors.soldering':'printing','outside.time':'day','outside.weather':'rain',
    'printers.a1':{value:'printing',progress:43},'printers.h2c':{value:'printing',progress:68},
    'panda.presence':'present','riley.presence':'present','heating.demand':'on','heating.temperature':{value:20.5,unit:'C'},
    'christmas.mode':'on','wardrobe.door':'open','scalextric.mode':mode==='race'?'on':'off','cheerlights.color':'#00ff80',
  };
  return Object.entries(values).map(([channel,value])=>({schema:1,channel,source:roomSource(channel),...(typeof value==='object'?value:{value})}));
}
