// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite synthetic stills from the actual fixed broadcast origin; no live feed.
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {roomSource} from '../public/room-contract.js';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';

const output=resolve(process.argv[2]??'artifacts/visual-fixes');
await mkdir(output,{recursive:true});
const values={'lights.tall':'on','lights.small':'on','lights.soldering':'on','lights.ceiling':'on',
  'monitors.working':'project','monitors.soldering':'music','outside.time':'day','outside.weather':'rain',
  'printers.a1':'idle','printers.h2c':'idle','panda.presence':'absent','riley.presence':'absent',
  'heating.demand':'off','heating.temperature':'unknown','christmas.mode':'off','wardrobe.door':'closed',
  'scalextric.mode':'off','cheerlights.color':'#008000'};
await withOfflineRoomCapture(async({captureDisplay,sceneSha256})=>{
  for(const time of ['day','night']){
    values['outside.time']=time;
    const records=Object.entries(values).map(([channel,value])=>({schema:1,channel,value,source:roomSource(channel)}));
    await writeFile(join(output,`${time}-panorama.png`),await captureDisplay(records,1));
  }
  await writeFile(join(output,'scene-sha256.txt'),sceneSha256+'\n');
},{sceneBundle:await readFile(new URL('../public/room3d.bundle.js',import.meta.url))});
for(const [name,yaw] of [['window',0],['screens',40],['desk',90],['couch',180],['guest',-90]]){
  execFileSync('ffmpeg',['-hide_banner','-loglevel','error','-y','-i',join(output,'day-panorama.png'),
    '-vf',`v360=input=equirect:output=flat:yaw=${yaw}:pitch=${name==='screens'?-25:-10}:h_fov=100:v_fov=70:w=1280:h=800`,
    '-frames:v','1',join(output,`${name}.png`)],{timeout:15000});
}
console.log(JSON.stringify({ok:true,output,synthetic:true,liveUpdated:false}));
