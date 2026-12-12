// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
import * as THREE from 'three';

// A removable, original holiday layer. No household reference images or textures.
export function makeChristmasRoom(){
  const root=new THREE.Group();root.name='christmasRoom';root.visible=false;
  const materials=[],geometries=[];
  const material=(color,options={})=>{const m=new THREE.MeshStandardMaterial({color,roughness:.8,...options});materials.push(m);return m;};
  const mesh=(geometry,mat,parent,position,name)=>{
    geometries.push(geometry);const item=new THREE.Mesh(geometry,mat);item.name=name;
    item.position.set(...position);item.castShadow=true;item.receiveShadow=true;parent.add(item);return item;
  };
  const green=material('#24533b'),darkGreen=material('#1a402f'),gold=material('#ccaa57',{metalness:.5,roughness:.3});
  const red=material('#a94745'),cream=material('#eee4cb'),ribbon=material('#d5b66d');
  const tree=new THREE.Group();tree.name='christmasTree';tree.position.set(.7,.005,-1.65);root.add(tree);
  mesh(new THREE.CylinderGeometry(.065,.08,.28,10),material('#684c36'),tree,[0,.14,0],'treeTrunk');
  const tiers=[{radius:.46,height:.72,bottom:.25},{radius:.35,height:.68,bottom:.6},{radius:.23,height:.66,bottom:.91}];
  tiers.forEach(({radius,height,bottom},i)=>mesh(new THREE.ConeGeometry(radius,height,14),i%2?darkGreen:green,tree,[0,bottom+height/2,0],'treeBranches'));
  const bulbMaterial=material('#eeeeee',{emissive:'#ffffff',emissiveIntensity:0});
  const bulbMaterials=[];
  const bulbGeometry=new THREE.SphereGeometry(.014,8,6);geometries.push(bulbGeometry);
  const wire=[];
  for(let i=0;i<64;i++){
    const y=.28+i*1.22/63,angle=i*Math.PI*10/63;
    const radius=Math.max(...tiers.map(t=>y>=t.bottom && y<=t.bottom+t.height?t.radius*(1-(y-t.bottom)/t.height):0))+.018;
    const point=new THREE.Vector3(Math.cos(angle)*radius,y,Math.sin(angle)*radius);wire.push(point);
    const bulbMat=bulbMaterial.clone();materials.push(bulbMat);bulbMaterials.push(bulbMat);
    const bulb=new THREE.Mesh(bulbGeometry,bulbMat);bulb.name='christmasBulb';bulb.position.copy(point);tree.add(bulb);
  }
  mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(wire),160,.004,4,false),darkGreen,tree,[0,0,0],'treeLightWire');
  const angel=new THREE.Group();angel.name='treeAngel';angel.position.set(0,1.57,0);tree.add(angel);
  mesh(new THREE.ConeGeometry(.055,.13,12),cream,angel,[0,.065,0],'angelDress');
  mesh(new THREE.SphereGeometry(.027,10,8),cream,angel,[0,.165,0],'angelHead');
  for(const side of [-1,1]){
    const wing=mesh(new THREE.SphereGeometry(.06,10,8),gold,angel,[side*.056,.12,-.025],'angelWing');
    wing.scale.set(.7,1.1,.14);wing.rotation.z=side*-.5;
  }
  const halo=mesh(new THREE.TorusGeometry(.035,.004,6,16),gold,angel,[0,.213,0],'angelHalo');
  halo.rotation.x=Math.PI/2;
  for(let i=0;i<14;i++){
    const angle=i*2.4,y=.38+(i%5)*.19;
    const r=Math.max(...tiers.map(t=>y>=t.bottom && y<=t.bottom+t.height?t.radius*(1-(y-t.bottom)/t.height):0))+.02;
    mesh(new THREE.SphereGeometry(.027,8,6),i%2?gold:red,tree,[Math.cos(angle)*r,y,Math.sin(angle)*r],'treeBauble');
  }
  for(const [x,z,size,mat] of [[-.31,.25,.19,red],[.24,.26,.23,cream],[.02,.37,.15,green]]){
    mesh(new THREE.BoxGeometry(size,size*.7,size),mat,tree,[x,size*.35,z],'christmasPresent');
    mesh(new THREE.BoxGeometry(size+.004,.018,.025),ribbon,tree,[x,size*.7+.008,z],'presentRibbon');
    mesh(new THREE.BoxGeometry(.025,.018,size+.004),ribbon,tree,[x,size*.7+.008,z],'presentRibbon');
  }
  // Cards and garlands sit inside the walls, not across the room or doorway.
  for(const side of [-1,1]){
    const points=[];
    for(let i=0;i<=24;i++){
      const t=i/24,y=2.2-.11*Math.sin(t*Math.PI),z=-1.55+t*2.85;
      points.push(new THREE.Vector3(side*2.14,y,z));
      if(i%4===0)mesh(new THREE.SphereGeometry(.028,8,6),i%8?red:gold,root,[side*2.12,y-.04,z],'garlandBauble');
    }
    mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points),40,.022,5,false),green,root,[0,0,0],'christmasGarland');
  }
  // Centre over the exposed guest-couch wall, clear of the wardrobe at -X
  // and the doorway at +X. Keep cards, pegs and string on the same anchor.
  const cardStart=-1.05,cardSpan=1.6,cardHeight=2.3;
  const cardString=[];
  for(let i=0;i<=20;i++){const t=i/20;cardString.push(new THREE.Vector3(cardStart+t*cardSpan,cardHeight-.1*Math.sin(t*Math.PI),2.3));}
  mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(cardString),32,.004,4,false),ribbon,root,[0,0,0],'christmasCardString');
  for(let i=0;i<9;i++){
    const t=(i+.5)/9,y=cardHeight-.1*Math.sin(t*Math.PI),x=cardStart+t*cardSpan;
    const card=mesh(new THREE.BoxGeometry(.12,.17,.008),i%2?cream:red,root,[x,y-.12,2.3],'christmasCard');card.rotation.z=(i%3-1)*.09;
    mesh(new THREE.BoxGeometry(.018,.04,.012),gold,root,[x,y-.02,2.3],'cardPeg');
  }
  const light=new THREE.PointLight('#ffffff',0,2.4,2);light.position.set(0,.9,.13);tree.add(light);
  return {
    root,cheerlights:{material:bulbMaterial,materials:[bulbMaterial,...bulbMaterials],light},
    setMode(value){if(!['on','off'].includes(value))throw new TypeError('Invalid Christmas mode');root.visible=value==='on';},
    animate(seconds){
      if(!Number.isFinite(seconds)||seconds<0)throw new TypeError('Finite twinkle time required');
      // Slow four-second brightness variation only: all bulbs retain the same
      // observed CheerLights hue. Unknown/stale input leaves the base at zero.
      bulbMaterials.forEach((mat,i)=>{mat.emissiveIntensity=bulbMaterial.emissiveIntensity*(.825+.175*Math.sin(seconds*Math.PI/2+i*2.399963));});
    },
    dispose(){for(const geometry of new Set(geometries))geometry.dispose();for(const mat of materials)mat.dispose();}
  };
}
