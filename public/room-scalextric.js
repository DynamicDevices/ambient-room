// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import * as THREE from 'three';
import {roomLoopTime,roomLoopAngle} from './room-animation.js';

const HALF_STRAIGHT=.4;
export const RACE_LANES=Object.freeze({red:.225,blue:.315});

// Constant-distance sampling of two straights and semicircular ends; no jump
// across the start line and no shortcut through the centre of the oval.
export function sampleRaceLane(laps,radius){
  if(!Number.isFinite(laps) || !Number.isFinite(radius) || radius<=0)throw new TypeError('Finite lap and positive radius required');
  const perimeter=4*HALF_STRAIGHT+2*Math.PI*radius;
  let distance=((laps%1)+1)%1*perimeter;
  if(distance<2*HALF_STRAIGHT)return {x:radius,z:-HALF_STRAIGHT+distance,yaw:0};
  distance-=2*HALF_STRAIGHT;
  if(distance<Math.PI*radius){const a=distance/radius;return {x:radius*Math.cos(a),z:HALF_STRAIGHT+radius*Math.sin(a),yaw:-a};}
  distance-=Math.PI*radius;
  if(distance<2*HALF_STRAIGHT)return {x:-radius,z:HALF_STRAIGHT-distance,yaw:-Math.PI};
  const a=Math.PI+(distance-2*HALF_STRAIGHT)/radius;
  return {x:radius*Math.cos(a),z:-HALF_STRAIGHT+radius*Math.sin(a),yaw:-a};
}

export function racePose(seconds,lane){
  if(!Number.isFinite(seconds) || seconds<0 || !Object.hasOwn(RACE_LANES,lane))throw new TypeError('Valid race time and lane required');
  // Both always move forward; a gentle pace difference lets them trade the lead.
  const wave=.055*Math.sin(roomLoopAngle(seconds));
  const laps=seconds/8+(lane==='red'?wave:.07-wave);
  const loopLaps=roomLoopTime(seconds)/8+(lane==='red'?wave:.07-wave);
  return {...sampleRaceLane(loopLaps,RACE_LANES[lane]),laps};
}

export function makeScalextric(){
  const root=new THREE.Group();root.name='scalextricTrack';root.visible=false;
  const geometries=[],materials=[];
  const mat=(color,options={})=>{const material=new THREE.MeshStandardMaterial({color,roughness:.7,...options});materials.push(material);return material;};
  const asphalt=mat('#20252a'),black=mat('#11161b'),metal=mat('#aeb5b7',{metalness:.65,roughness:.4});
  function mesh(geometry,material,parent,position,name){geometries.push(geometry);const item=new THREE.Mesh(geometry,material);item.position.set(...position);item.name=name;item.castShadow=true;item.receiveShadow=true;parent.add(item);return item;}
  function outline(radius){const path=new THREE.Shape();path.moveTo(radius,-HALF_STRAIGHT);path.lineTo(radius,HALF_STRAIGHT);path.absarc(0,HALF_STRAIGHT,radius,0,Math.PI,false);path.lineTo(-radius,-HALF_STRAIGHT);path.absarc(0,-HALF_STRAIGHT,radius,Math.PI,2*Math.PI,false);path.closePath();return path;}
  const roadShape=outline(.36);roadShape.holes.push(outline(.18));
  const roadGeometry=new THREE.ShapeGeometry(roadShape,64);roadGeometry.rotateX(-Math.PI/2);
  mesh(roadGeometry,asphalt,root,[0,.022,0],'raceRoad');
  function laneLine(radius,color,name){
    const points=Array.from({length:240},(_,i)=>{const pose=sampleRaceLane(i/240,radius);return new THREE.Vector3(pose.x,.024,pose.z);});
    const geometry=new THREE.BufferGeometry().setFromPoints(points);geometries.push(geometry);
    const material=new THREE.LineBasicMaterial({color});materials.push(material);
    const line=new THREE.LineLoop(geometry,material);line.name=name;root.add(line);
  }
  for(const radius of Object.values(RACE_LANES)){
    laneLine(radius,'#090d11','raceSlot');
    for(const offset of [-.007,.007])laneLine(radius+offset,'#c1c6c3','raceConductor');
  }
  const white=mat('#e6e5dc');
  for(let row=0;row<2;row++)for(let column=0;column<6;column++)mesh(new THREE.BoxGeometry(.03,.002,.025),(row+column)%2?black:white,root,[.195+column*.03,.025,-.13+row*.025],'raceStartGrid');
  // Small unbranded control pad, recalling the reference without copying logos.
  mesh(new THREE.BoxGeometry(.055,.016,.085),black,root,[.407,.025,-.15],'raceControlPad');
  mesh(new THREE.BoxGeometry(.018,.008,.025),mat('#bb514a'),root,[.407,.037,-.13],'raceControlButton');
  const cars={};
  for(const [lane,color] of [['red','#d74943'],['blue','#377bc8']]){
    const car=new THREE.Group();car.name=lane+'RaceCar';root.add(car);cars[lane]=car;
    const paint=mat(color),glass=mat('#334c59',{metalness:.2,roughness:.3});
    mesh(new THREE.BoxGeometry(.067,.017,.127),black,car,[0,.043,0],'carChassis');
    mesh(new THREE.BoxGeometry(.066,.025,.115),paint,car,[0,.060,0],'carBody');
    mesh(new THREE.BoxGeometry(.049,.024,.058),glass,car,[0,.082,-.008],'carWindows');
    mesh(new THREE.BoxGeometry(.051,.007,.035),paint,car,[0,.098,-.013],'carRoof');
    for(const side of [-1,1])for(const z of [-.04,.04]){
      const wheel=mesh(new THREE.CylinderGeometry(.017,.017,.009,10),black,car,[side*.035,.039,z],'raceWheel');wheel.rotation.z=Math.PI/2;
      const hub=mesh(new THREE.CylinderGeometry(.008,.008,.01,8),metal,car,[side*.036,.039,z],'raceHub');hub.rotation.z=Math.PI/2;
    }
  }
  function animate(seconds){
    if(!Number.isFinite(seconds) || seconds<0)throw new TypeError('Valid animation time required');
    if(!root.visible)return;
    for(const [lane,car] of Object.entries(cars)){const pose=racePose(seconds,lane);car.position.set(pose.x,0,pose.z);car.rotation.y=pose.yaw;car.userData.laps=pose.laps;}
  }
  return {root,cars,animate,setMode(value){if(!['on','off'].includes(value))throw new TypeError('Invalid race mode');root.visible=value==='on';if(root.visible)animate(0);},dispose(){for(const geometry of geometries)geometry.dispose();for(const material of materials)material.dispose();}};
}
