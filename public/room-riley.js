// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import * as THREE from 'three';
import {roomLoopTime,roomLoopAngle,roomLoopPulse} from './room-animation.js';

// Original stylised cat; the private reference photograph is never embedded.
export function makeRiley(){
  const root=new THREE.Group();root.name='riley';root.position.set(.62,.026,-.4);root.rotation.y=.5;root.visible=false;
  const materials=[],geometries=[];
  const material=(color,options={})=>{const m=new THREE.MeshStandardMaterial({color,roughness:.95,...options});materials.push(m);return m;};
  const white=material('#eeeae1'),tabby=material('#827b67'),stripe=material('#494b40');
  const pink=material('#cb9a9b'),green=material('#b5bd91',{roughness:.35}),black=material('#202727');
  const collar=material('#66506f'),bell=material('#ba9c50',{metalness:.7,roughness:.3});
  const sphere=new THREE.SphereGeometry(1,16,12);geometries.push(sphere);
  function oval(parent,name,mat,scale,position,tilt=0){const item=new THREE.Mesh(sphere,mat);item.name=name;item.scale.set(...scale);item.position.set(...position);item.rotation.z=tilt;item.castShadow=true;item.receiveShadow=true;parent.add(item);return item;}
  const body=new THREE.Group();body.name='rileyBody';root.add(body);
  oval(body,'rileyWhiteCoat',white,[.135,.10,.225],[0,.12,-.03]);
  oval(body,'rileyTabbySaddle',tabby,[.13,.043,.19],[0,.193,-.06]);
  for(let i=0;i<5;i++)oval(body,'rileyBackStripe',stripe,[.118,.012,.014],[0,.226,-.19+i*.065],(i%2?1:-1)*.04);
  for(const side of [-1,1])oval(body,'rileyPaw',white,[.05,.026,.072],[side*.068,.027,.17]);
  const head=new THREE.Group();head.name='rileyHead';head.position.set(0,.255,.17);root.add(head);
  oval(head,'rileyWhiteFace',white,[.108,.095,.085],[0,0,0]);
  for(const side of [-1,1]){
    oval(head,'rileyForeheadPatch',tabby,[.039,.055,.022],[side*.061,.057,.058],side*.22);
    oval(head,'rileyForeheadStripe',stripe,[.009,.033,.007],[side*.06,.074,.078],side*.25);
    const earGeometry=new THREE.ConeGeometry(.049,.115,3);geometries.push(earGeometry);
    const ear=new THREE.Mesh(earGeometry,tabby);ear.name='rileyEar';ear.position.set(side*.078,.113,-.006);ear.rotation.z=-side*.18;head.add(ear);
    const inner=new THREE.Mesh(earGeometry,pink);inner.name='rileyInnerEar';inner.scale.set(.55,.7,.5);inner.position.set(side*.078,.117,.018);inner.rotation.copy(ear.rotation);head.add(inner);
    oval(head,'rileyEye',green,[.026,.022,.009],[side*.047,.005,.078],side*.12);
    oval(head,'rileyPupil',black,[.010,.018,.004],[side*.047,.005,.086],side*.12);
    oval(head,'rileyMuzzle',white,[.039,.028,.022],[side*.025,-.03,.078]);
  }
  oval(head,'rileyPinkNose',pink,[.018,.012,.009],[0,-.021,.101]);
  oval(head,'rileyCollar',collar,[.078,.014,.063],[0,-.076,-.004]);
  oval(head,'rileyBell',bell,[.022,.025,.02],[0,-.097,.06]);
  const tail=new THREE.Group();tail.name='rileyTail';tail.position.set(.10,.055,-.15);root.add(tail);
  const curve=new THREE.CatmullRomCurve3([new THREE.Vector3(0,0,0),new THREE.Vector3(.13,0,-.10),new THREE.Vector3(.16,-.01,.07),new THREE.Vector3(.05,-.005,.19)]);
  const tailGeometry=new THREE.TubeGeometry(curve,24,.024,8,false);geometries.push(tailGeometry);
  const tailMesh=new THREE.Mesh(tailGeometry,tabby);tail.add(tailMesh);
  let presence='unknown';root.userData.presence=presence;
  function animate(seconds){
    if(!Number.isFinite(seconds))throw new TypeError('Finite animation time required');
    const active=presence==='present',t=roomLoopAngle(active?seconds:0),phase=roomLoopTime(active?seconds:0)%8;
    const stretch=active?roomLoopPulse(seconds,8.5,3):0;
    body.scale.y=(active?1+.015*Math.sin(t*4):1)*(1-.035*stretch);
    body.scale.z=1+.07*stretch;
    head.position.set(0,.255-.008*stretch,.17+.02*stretch);
    for(const child of body.children)if(child.name==='rileyPaw')child.position.z=.17+.025*stretch;
    tail.rotation.y=active?.10*Math.sin(t*2):0;
    head.rotation.z=active?.025*Math.sin(t):0;
    const blink=active && phase<.16?.08+.92*Math.abs((phase-.08)/.08):1;
    for(const child of head.children)if(['rileyEye','rileyPupil'].includes(child.name))child.scale.y=(child.name==='rileyEye'?.022:.018)*blink;
  }
  return {
    root,animate,
    setPresence(value){if(!['present','absent','unknown'].includes(value))throw new TypeError('Invalid Riley presence');presence=value;root.userData.presence=value;root.visible=value==='present';animate(0);},
    dispose(){for(const geometry of geometries)geometry.dispose();for(const mat of materials)mat.dispose();}
  };
}
