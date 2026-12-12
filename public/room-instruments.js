// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import * as THREE from 'three';
import {roomLoopTime,roomLoopAngle} from './room-animation.js';
import {drawRoomPlayer,playerSnapshot} from './room-player-display.js';

const canvasDefault=()=>document.createElement('canvas');
const monitorPresets=['off','project','code','printing','music','unknown','unavailable'];
const printerStates=['idle','printing','paused','complete','fault','unknown','unavailable'];
function finiteTime(seconds){if(!Number.isFinite(seconds))throw new TypeError('Finite animation time required');}

// Original, finite display presets only. No URLs, household screens or supplied
// strings are ever rendered as monitor content.
export function makeMonitorDisplay(material,{canvasFactory=canvasDefault}={}){
  const canvas=canvasFactory();canvas.width=640;canvas.height=360;
  const context=canvas.getContext('2d');
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
  const prior={map:material.map,emissiveMap:material.emissiveMap};
  material.map=texture;material.emissiveMap=texture;material.needsUpdate=true;
  let current,playbackKey=null;
  function setPreset(preset){
    if(!monitorPresets.includes(preset))throw new TypeError('Unsupported display preset');
    if(current===preset)return;current=preset;playbackKey=null;
    material.userData.preset=preset;
    context.fillStyle=preset==='off'?'#080c10':'#102032';context.fillRect(0,0,640,360);
    context.fillStyle='#9dc4d3';context.font='26px sans-serif';
    const titles={project:'AMBIENT ROOM',code:'ORIGINAL DEMO CODE',printing:'PRINT WORKSHOP',music:'GENTLE TUNES',unknown:'DISPLAY STATE UNKNOWN',unavailable:'DISPLAY UNAVAILABLE'};
    if(preset!=='off')context.fillText(titles[preset],28,45);
    if(preset==='project'){
      context.strokeStyle='#7ed6c4';context.lineWidth=7;context.strokeRect(220,100,200,170);
      context.strokeRect(265,135,50,65);context.strokeRect(342,181,48,70);
      context.fillStyle='#83bcae';context.fillRect(187,269,266,10);
    }else if(preset==='code'){
      const lines=['const room = makeRoom();','room.observe("light");','// Read only. Stay curious.','render(room);'];
      context.font='23px monospace';lines.forEach((text,i)=>context.fillText(text,30,112+i*48));
    }else if(preset==='printing'){
      context.strokeStyle='#a8d7c6';context.lineWidth=8;context.strokeRect(185,95,260,175);
      context.fillStyle='#dcad70';context.fillRect(270,170,90,90);
      context.font='20px sans-serif';context.fillText('Manual preset — not printer status',80,327);
    }else if(preset==='music'){
      drawRoomPlayer(context,playerSnapshot({playlist:[],positionSeconds:null,known:false}));
    }
    material.color.set('#ffffff');material.emissive.set('#ffffff');
    material.emissiveIntensity=preset==='off'?0:.55;texture.needsUpdate=true;
  }
  setPreset('unknown');
  return {setPreset,setPlayback(snapshot,options={}){
    if(current!=='music')return false;
    const key=JSON.stringify([snapshot,options]);if(playbackKey===key)return false;
    drawRoomPlayer(context,snapshot,options);playbackKey=key;texture.needsUpdate=true;return true;
  },dispose(){material.map=prior.map;material.emissiveMap=prior.emissiveMap;material.needsUpdate=true;texture.dispose();}};
}

function makeLabel(canvasFactory,width=.36){
  const canvas=canvasFactory();canvas.width=512;canvas.height=128;
  const context=canvas.getContext('2d'),texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
  const material=new THREE.MeshBasicMaterial({map:texture,transparent:true,side:THREE.DoubleSide,toneMapped:false});
  const geometry=new THREE.PlaneGeometry(width,width/4),mesh=new THREE.Mesh(geometry,material);
  return {mesh,write(text,color='#d0d5da'){
    context.fillStyle='#17212a';context.fillRect(0,0,512,128);
    context.fillStyle=color;context.font='72px sans-serif';context.textAlign='center';context.textBaseline='middle';context.fillText(text,256,64,480);
    material.map.needsUpdate=true;mesh.userData.text=text;
  },dispose(){texture.dispose();geometry.dispose();material.dispose();}};
}

export function makePrinterActivity({name,head=null,canvasFactory=canvasDefault}={}){
  if(!['A1 Mini','H2C'].includes(name))throw new TypeError('Unsupported printer');
  const root=new THREE.Group();root.name=name==='H2C'?'h2cActivity':'a1Activity';
  const geometry=new THREE.BoxGeometry(1,1,1);
  const modelMaterial=new THREE.MeshStandardMaterial({color:'#78afa7',roughness:.7});
  const model=new THREE.Mesh(geometry,modelMaterial);model.name='printedObject';root.add(model);
  const barMaterial=new THREE.MeshBasicMaterial({color:'#78afa7'});
  const bar=new THREE.Mesh(geometry,barMaterial);bar.position.set(-.11,-.025,.14);bar.scale.set(.001,.012,.008);root.add(bar);
  const label=makeLabel(canvasFactory,.32);label.mesh.position.set(0,-.065,.145);root.add(label.mesh);
  const headOrigin=head?.position.clone();let state='unknown',progress=null;
  function setRecord(record={}){
    state=record.fresh!==false&&printerStates.includes(record.value)?record.value:'unknown';
    progress=['printing','paused','complete'].includes(state)&&Number.isFinite(record.progress)&&record.progress>=0&&record.progress<=100?record.progress:null;
    root.userData={state,progress};
    // A material glow, not another runtime light or a physical printer command.
    modelMaterial.emissive.set('#d7a671');
    modelMaterial.emissiveIntensity=state==='complete'&&progress===100?.18:0;
    model.visible=progress!==null&&progress>0;
    const height=progress===null?0:.1*progress/100;model.scale.set(.12,height,.1);model.position.y=height/2;
    bar.visible=progress!==null;bar.scale.x=progress===null?.001:.22*progress/100;bar.position.x=-.11+bar.scale.x/2;
    const text=`${name}: ${state}${progress===null?'':` ${Math.round(progress)}%`}`;
    label.write(text,state==='fault'?'#ef9b8a':state==='printing'?'#9bdfbe':'#d0d5da');
    if(head&&state!=='printing')head.position.copy(headOrigin);
  }
  setRecord();
  return {root,model,bar,setRecord,animate(seconds){
    finiteTime(seconds);
    if(head&&state==='printing'){head.position.copy(headOrigin);head.position.x+=Math.sin(roomLoopAngle(seconds)*5)*.07;}
  },dispose(){if(head)head.position.copy(headOrigin);geometry.dispose();modelMaterial.dispose();barMaterial.dispose();label.dispose();}};
}

export function makeHeatingIndicator(material,{canvasFactory=canvasDefault}={}){
  const root=new THREE.Group();root.name='heatingIndicator';
  const label=makeLabel(canvasFactory,.6);root.add(label.mesh);
  const geometry=new THREE.SphereGeometry(.012,6,4),heatMaterial=new THREE.MeshBasicMaterial({color:'#d7aa78',transparent:true,opacity:.35});
  const wisps=Array.from({length:6},(_,i)=>{
    const mesh=new THREE.Mesh(geometry,heatMaterial);mesh.position.x=-.25+i*.1;root.add(mesh);return mesh;
  });
  let demand='unknown';
  function setRecords(demandRecord={},temperature={}){
    demand=demandRecord.fresh!==false&&['on','off','unknown','unavailable'].includes(demandRecord.value)?demandRecord.value:'unknown';
    const valid=temperature.fresh!==false&&typeof temperature.value==='number'&&Number.isFinite(temperature.value)&&['C','F'].includes(temperature.unit);
    const text=valid?temperature.value.toFixed(1)+'°'+temperature.unit:
      demand==='on'?'HEAT ON':demand==='off'?'HEAT OFF':demand==='unavailable'?'NO DATA':'HEAT ?';
    root.userData={demand,temperature:valid?temperature.value:null,unit:valid?temperature.unit:null};label.write(text);
    material.color.set(demand==='on'?'#d5bb9c':'#b4b5ac');
    material.emissive.set('#bd7132');material.emissiveIntensity=demand==='on'?.12:0;
    for(const wisp of wisps)wisp.visible=demand==='on';
  }
  setRecords();
  return {root,wisps,setRecords,animate(seconds){finiteTime(seconds);const t=roomLoopTime(seconds),angle=roomLoopAngle(seconds);if(demand==='on')wisps.forEach((wisp,i)=>{wisp.position.y=.12+((t*.15+i*.07)%.4);wisp.position.z=Math.sin(angle*3+i)*.015;});},
    dispose(){geometry.dispose();heatMaterial.dispose();label.dispose();}};
}

export function makeBayWeather(width){
  if(!Number.isFinite(width)||width<=0||width>3)throw new TypeError('Bounded bay width required');
  const root=new THREE.Group();root.name='bayWeather';
  // Unidentifying model scenery, not a camera feed or sensed traffic. The view
  // sits beyond the transparent pane; weather remains driven by typed state.
  const skyGeometry=new THREE.PlaneGeometry(width-.09,1.75);
  const skyMaterial=new THREE.MeshBasicMaterial({color:'#7d8b9b',toneMapped:false});
  const sky=new THREE.Mesh(skyGeometry,skyMaterial);sky.position.set(0,1.52,-.09);root.add(sky);
  const groundGeometry=new THREE.PlaneGeometry(width-.09,.25);
  const groundMaterial=new THREE.MeshBasicMaterial({color:'#515f59',toneMapped:false});
  const ground=new THREE.Mesh(groundGeometry,groundMaterial);ground.position.set(0,.77,-.085);root.add(ground);
  sky.name='modelExteriorSky';ground.name='modelExteriorGround';
  const landscapeGeometry=new THREE.CircleGeometry(1,16);
  const landscapeMaterial=new THREE.MeshBasicMaterial({color:'#617369',toneMapped:false});
  for(let i=0;i<3;i++){
    const hedge=new THREE.Mesh(landscapeGeometry,landscapeMaterial);
    hedge.position.set((i-1)*(width-.12)*.29,.89,-.08);
    hedge.scale.set((width-.12)*.21,.13+(i%2)*.04,1);root.add(hedge);
  }
  root.userData.exterior='stylised model, not a camera feed';
  const rainMaterial=new THREE.LineBasicMaterial({color:'#e4eef8',transparent:true,opacity:.75});
  const geometry=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0,0,0),new THREE.Vector3(-.018,.085,0)]);
  const rain=Array.from({length:24},(_,i)=>{
    const drop=new THREE.Line(geometry,rainMaterial);drop.position.set((i*17%24)/24*(width-.16)-(width-.16)/2,.75+(i*11%24)/24*1.5,-.008);root.add(drop);return drop;
  });
  const cloudMaterial=new THREE.MeshBasicMaterial({color:'#9cabb6',transparent:true,opacity:.45});
  const cloudGeometry=new THREE.CircleGeometry(1,16);
  const clouds=Array.from({length:3},(_,i)=>{
    const cloud=new THREE.Mesh(cloudGeometry,cloudMaterial);cloud.position.set((i-1)*width*.22,2.1+(i%2)*.06,-.01);cloud.scale.set(width*.21,.13,1);root.add(cloud);return cloud;
  });
  // Small outside-only headlights are decorative, never traffic telemetry.
  // Their geometry stays inside each window and shares the seamless room loop.
  const headlights=new THREE.Group();headlights.name='decorativeHeadlights';
  headlights.userData.source='decorative';root.add(headlights);
  const headlightGeometry=new THREE.CircleGeometry(.025,12);
  const headlightMaterial=new THREE.MeshBasicMaterial({color:'#e4dab9',transparent:true,opacity:0,depthWrite:false});
  for(const x of [-.045,.045]){
    const light=new THREE.Mesh(headlightGeometry,headlightMaterial);light.position.set(x,0,0);light.scale.set(1.7,.6,1);headlights.add(light);
  }
  headlights.position.set(0,.84,-.006);headlights.visible=false;
  let weather='unknown',time='unknown';
  function paintExterior(){
    const overcast=['cloud','rain','storm'].includes(weather);
    skyMaterial.color.set(time==='night'?'#17283d':time==='day'?(overcast?'#8b9ba8':'#a9c5d5'):(overcast?'#727f90':'#8498af'));
    groundMaterial.color.set(time==='night'?'#26332f':overcast?'#53605a':'#617166');
    landscapeMaterial.color.set(time==='night'?'#24382f':'#566e5c');
  }
  function setTime(value){
    time=['day','dusk','night','unknown','unavailable'].includes(value)?value:'unknown';
    root.userData.time=time;headlights.visible=false;headlightMaterial.opacity=0;
    paintExterior();
  }
  function setWeather(value){
    weather=['clear','cloud','rain','storm','unknown','unavailable'].includes(value)?value:'unknown';root.userData.weather=weather;
    for(const drop of rain)drop.visible=['rain','storm'].includes(weather);
    for(const cloud of clouds)cloud.visible=['cloud','rain','storm'].includes(weather);
    cloudMaterial.color.set(weather==='storm'?'#637587':'#9cabb6');
    rainMaterial.opacity=weather==='storm'?.9:.75;
    paintExterior();
  }
  setWeather('unknown');
  return {root,rain,clouds,headlights,setWeather,setTime,animate(seconds){
    finiteTime(seconds);const t=roomLoopTime(seconds);
    if(['rain','storm'].includes(weather))rain.forEach((drop,i)=>{drop.position.y=.72+(1-(t*(weather==='storm'?1.125:.625)+i*.137)%1)*1.55;});
    const pass=(t-11)/3;
    headlights.visible=time==='night'&&pass>0&&pass<1;
    headlightMaterial.opacity=headlights.visible?Math.sin(pass*Math.PI)**2*.28:0;
    headlights.position.x=(Math.min(1,Math.max(0,pass))-.5)*(width-.3);
  },
    dispose(){geometry.dispose();rainMaterial.dispose();cloudGeometry.dispose();cloudMaterial.dispose();headlightGeometry.dispose();headlightMaterial.dispose();skyGeometry.dispose();skyMaterial.dispose();groundGeometry.dispose();groundMaterial.dispose();landscapeGeometry.dispose();landscapeMaterial.dispose();}};
}
