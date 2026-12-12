// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import * as THREE from 'three';
import {roomLoopAngle,roomLoopPulse} from './room-animation.js';

// Original procedural interpretation of Alex's private Panda reference. No
// photograph, texture extracted from it, or identifying background is embedded.
export function makePanda() {
  const root=new THREE.Group();root.name='panda';root.position.set(.9,.022,.82);root.rotation.y=.5;
  const pose=new THREE.Group();pose.name='pandaLounge';root.add(pose);
  const white=new THREE.MeshStandardMaterial({color:'#eee9dc',roughness:1});
  const black=new THREE.MeshStandardMaterial({color:'#222528',roughness:.9});
  const nose=new THREE.MeshStandardMaterial({color:'#171b20',roughness:.48});
  const eye=new THREE.MeshStandardMaterial({color:'#161b21',roughness:.18});
  const pink=new THREE.MeshStandardMaterial({color:'#c87586',roughness:.8});
  const glint=new THREE.MeshStandardMaterial({color:'#ffffff',roughness:.1});
  const geometry=new THREE.SphereGeometry(1,16,12);
  const furNames=new Set(['coatFeather','chestFeather','tailPlume','earFeather']);
  const furBatches=new Map(),instances=[];
  function oval(parent,name,material,scale,position,tilt=0){
    const mesh=new THREE.Mesh(geometry,material);mesh.name=name;mesh.scale.set(...scale);mesh.position.set(...position);
    mesh.rotation.z=tilt;mesh.castShadow=true;mesh.receiveShadow=true;
    if(furNames.has(name)){
      if(!furBatches.has(parent))furBatches.set(parent,new Map());
      const batches=furBatches.get(parent);
      if(!batches.has(name))batches.set(name,[]);
      batches.get(name).push(mesh);
    }else parent.add(mesh);
    return mesh;
  }
  const body=new THREE.Group();body.name='pandaBody';pose.add(body);
  oval(body,'whiteCoat',white,[.155,.105,.235],[0,.145,-.045]);
  oval(body,'haunchLeft',white,[.095,.08,.14],[-.105,.10,-.11]);
  oval(body,'haunchRight',white,[.095,.08,.14],[.105,.10,-.11]);
  for(const side of [-1,1]){
    oval(body,'frontLeg',white,[.036,.037,.115],[side*.062,.055,.14],side*.1);
    oval(body,'frontPaw',white,[.05,.027,.07],[side*.074,.027,.24]);
  }
  // Overlapping wisps keep the coat shaggy without tipping the face into the rug.
  for(let i=0;i<80;i++){
    const v=-.55+(i+.5)/80*1.55,angle=i*2.39996323,r=Math.sqrt(1-v*v);
    oval(body,'coatFeather',white,[.025,.035,.055],
      [Math.cos(angle)*r*.15,.145+v*.10,-.045+Math.sin(angle)*r*.225],Math.sin(angle)*.55);
  }
  // A soft ruff rather than copying photographic fur.
  for(let i=0;i<9;i++){
    const angle=(i-4)*.22;
    oval(body,'chestFeather',white,[.04,.075,.05],[Math.sin(angle)*.10,.19-Math.abs(i-4)*.007,.145],-angle*.55);
  }
  for(let i=0;i<5;i++)oval(body,'tailPlume',white,[.035,.04,.14],[-.12-i*.011,.075+i*.015,-.14],-.25-i*.08);
  const head=new THREE.Group();head.name='pandaHead';head.position.set(0,.265,.19);head.rotation.x=-.12;head.rotation.z=-.12;pose.add(head);
  oval(head,'headWhite',white,[.12,.112,.10],[0,.02,0]);
  for(const side of [-1,1]){
    oval(head,'blackEyePatch',black,[.066,.084,.026],[side*.063,.038,.077],side*.13);
    // Wide, dark ears with feathered ends: Panda's most distinctive silhouette.
    oval(head,'blackEar',black,[.083,.095,.03],[side*.155,.035,.005],side*.6);
    for(let i=0;i<6;i++)oval(head,'earFeather',black,[.017,.084-i*.004,.015],
      [side*(.14+i*.014),.018-i*.009,.022+i*.002],side*(.35+i*.10));
    oval(head,'eye',eye,[.023,.025,.013],[side*.052,.038,.105]);
    oval(head,'eyeGlint',glint,[.005,.006,.003],[side*.052-.006,.046,.117]);
    oval(head,'whiteMuzzle',white,[.039,.035,.029],[side*.028,-.022,.105]);
  }
  oval(head,'foreheadBlaze',white,[.032,.087,.015],[0,.047,.097]);
  oval(head,'nose',nose,[.028,.021,.017],[0,-.013,.139]);
  oval(head,'mouth',black,[.041,.012,.014],[.008,-.049,.119]);
  // Anchor at the mouth so a long rounded tongue slides out, not through the nose.
  const tongueRoot=new THREE.Group();tongueRoot.name='pandaTongue';tongueRoot.position.set(.016,-.05,.14);tongueRoot.rotation.z=.2;head.add(tongueRoot);
  oval(tongueRoot,'tongue',pink,[.019,.075,.009],[0,-.075,0]);
  // A removable festive RGB collar: the same live feed as the shelf and tree.
  const collar=new THREE.Group();collar.name='pandaChristmasCollar';collar.position.set(0,.235,.145);collar.visible=false;pose.add(collar);
  const collarBand=new THREE.MeshStandardMaterial({color:'#34434a',roughness:.7});
  const collarBulbs=new THREE.MeshStandardMaterial({color:'#eeeeee',emissive:'#ffffff',emissiveIntensity:0,roughness:.4});
  const collarGeometry=new THREE.TorusGeometry(.098,.012,6,24);
  const band=new THREE.Mesh(collarGeometry,collarBand);band.name='pandaCollarBand';band.rotation.x=Math.PI/2;collar.add(band);
  for(let i=0;i<12;i++){
    const angle=i*Math.PI/6;
    oval(collar,'pandaCollarBulb',collarBulbs,[.009,.009,.009],[Math.cos(angle)*.102,0,Math.sin(angle)*.102]);
  }
  const collarLight=new THREE.PointLight('#ffffff',0,.45,2);collarLight.name='pandaCollarLight';collarLight.position.z=.105;collar.add(collarLight);
  // Only static fur under each animated parent is instanced. Keep every
  // original ellipsoid, local transform, shared material and shadow receiver;
  // body/head motion, tongue and live collar references remain independent.
  for(const [parent,batches] of furBatches)for(const [name,shapes] of batches){
    const batch=new THREE.InstancedMesh(geometry,shapes[0].material,shapes.length);
    batch.name=name;batch.castShadow=true;batch.receiveShadow=true;
    shapes.forEach((shape,index)=>{shape.updateMatrix();batch.setMatrixAt(index,shape.matrix);});
    batch.instanceMatrix.needsUpdate=true;parent.add(batch);instances.push(batch);
  }
  furBatches.clear();
  let presence='unknown';root.visible=false;root.userData.presence=presence;
  function updatePose(seconds){
    const active=presence==='present';
    const t=roomLoopAngle(active?seconds:0);
    const settle=active?roomLoopPulse(seconds,5,3):0;
    // Slow, small rolls on the carpet rather than walking or spinning.
    pose.position.y=.008;
    pose.rotation.set(.025*Math.sin(t*2),0,.04+.10*Math.sin(t)*(1-.15*settle));
    body.scale.y=active?1+.012*Math.sin(t*5):1;
    body.position.set(0,.003*settle,-.004*settle);
    head.rotation.x=-.12-.025*settle;
    head.rotation.z=-.12+(active?.055*Math.sin(t*2):0);
    const extension=active?Math.max(0,Math.sin(t*4-.8)):0;
    tongueRoot.scale.y=.035+.965*extension;
    tongueRoot.visible=extension>.04;
  }
  updatePose(0);
  return {
    root,cheerlights:{material:collarBulbs,light:collarLight},
    setChristmasMode(value){
      if(!['on','off'].includes(value))throw new TypeError('Invalid Christmas mode');
      collar.visible=value==='on';
    },
    setPresence(value){
      if(!['present','absent','unknown'].includes(value))throw new TypeError('Invalid Panda presence');
      presence=value;root.userData.presence=value;root.visible=value==='present';
      updatePose(0);
    },
    animate(seconds){
      if(!Number.isFinite(seconds))throw new TypeError('Finite animation time required');
      updatePose(seconds);
    },
    dispose(){for(const batch of instances)batch.dispose();geometry.dispose();collarGeometry.dispose();for(const material of [white,black,nose,eye,pink,glint,collarBand,collarBulbs])material.dispose();}
  };
}
