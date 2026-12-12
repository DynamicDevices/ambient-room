// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import * as THREE from 'three';
import { placeRoomObject } from './room-layout.js';

export function addWorkshop({ room, box, cyl, rod, sphere, mat, black, trim, metal, screen }) {
  const group = name => { const object=placeRoomObject(new THREE.Group(),name);room.add(object);return object; };
  // Satin finishes catch the existing CheerLights point source as actual light
  // spill. Keep receiver albedo/emission neutral; missing colour extinguishes
  // the source rather than leaving a painted-on live colour on the furniture.
  const shelf=group('printerReturn'), wood=mat('benchWood','#795638',{roughness:.62});
  box(1.03,.065,1.08,0,.76,0,wood,shelf);
  for(const x of [-.46,.46])for(const z of [-.46,.46])box(.035,.72,.035,x,.36,z,black,shelf);
  for(const x of [-.49,.49])for(const z of [-.12,-.48])box(.035,1.36,.035,x,1.46,z,black,shelf);
  for(const y of [1.5,1.84,2.17])box(1.03,.035,.4,0,y,-.3,wood,shelf);
  // A1 mini: bed, single upright, cross rail and head. Four-spool AMS Lite beside it.
  const a1=new THREE.Group();a1.name='a1Assembly';a1.rotation.y=Math.PI/2;shelf.add(a1);
  const white=mat('printerWhite','#d4d8d5',{roughness:.52});
  // Front faces the room (+X), with the bed projecting ahead of the rear upright.
  box(.31,.045,.38,-.24,.82,.02,white,a1);box(.045,.44,.05,-.13,1.06,-.12,white,a1);
  rod([-.42,1.1,-.09],[-.09,1.1,-.09],.014,metal,a1);
  const a1Head=box(.095,.12,.08,-.29,1.07,.01,white,a1);box(.23,.015,.24,-.24,.86,.06,mat('printBed','#625339'),a1);
  for(const [i,y] of [1.06,1.32].entries())for(const [j,x] of [.12,.38].entries()){
    const reel=cyl(.115,.115,.06,x,y,-.15,mat('reel'+i+j,['#e1e2d9','#596778','#b8c5b7','#586267'][i*2+j]),a1);reel.rotation.x=Math.PI/2;
    const hub=cyl(.035,.035,.065,x,y,-.15,black,a1);hub.rotation.x=Math.PI/2;
    rod([x,y,-.12],[.2,1.04,-.09],.008,trim,a1);
  }
  const led=mat('led','#efd9ac',{emissive:'#ffd599',emissiveIntensity:1.5});
  for(const y of [1.5,1.84,2.17])for(const x of [-.47,.47])sphere(.025,x,y,-.08,led,shelf);
  // Separate RGB strip under the first shelf above the A1 Mini. The existing
  // warm workshop bulbs remain on their own shared power/control circuit.
  const cheerMaterial=mat('cheerlightsStrip','#e7e7e7',{emissive:'#ffffff',emissiveIntensity:0});
  const cheerStrip=box(.88,.012,.025,0,1.472,-.115,mat('cheerlightsBacking','#303632'),shelf);cheerStrip.name='cheerlightsStrip';
  // Photo reference: exposed individual SMD points, not a continuous diffuser.
  for(let i=0;i<32;i++){
    const pixel=box(.012,.006,.010,-.418+i*.836/31,1.464,-.101,cheerMaterial,shelf);
    pixel.name='cheerlightsPixel';
  }
  const cheerLight=new THREE.PointLight('#ffffff',0,1.5,2);cheerLight.position.set(0,1.43,-.115);shelf.add(cheerLight);
  box(.17,.07,.12,-.22,2.23,-.3,mat('piCase','#55715c'),shelf);
  box(.19,.13,.025,.22,2.25,-.25,black,shelf);box(.16,.1,.008,.22,2.25,-.23,screen,shelf);
  const tools=group('toolRacks');
  const holePositions=new Map([[black,[]],[metal,[]]]);
  for(let row=0;row<4;row++){
    const y=.5+row*.43;box(.62,.41,.025,0,y,0,row%2?trim:black,tools);
    for(let i=0;i<7;i++)for(let j=0;j<4;j++)holePositions.get(row%2?black:metal).push([-.25+i*.082,y-.14+j*.085,.017]);
    box(.52,.055,.07,0,y-.1,.05,row%2?black:trim,tools);
  }
  // Identical static holes share two draws per pass, not112. Use the existing
  // box factory's geometry/scale and shadow flags; printer heads and wardrobe
  // hinges remain independent animated objects. Materials stay shared/live.
  for(const [material,positions] of holePositions){
    const prototype=box(.012,.026,.004,0,0,0,material,tools);
    tools.remove(prototype);
    const holes=new THREE.InstancedMesh(prototype.geometry,material,positions.length);
    holes.name='toolRackHoles';holes.castShadow=prototype.castShadow;holes.receiveShadow=prototype.receiveShadow;
    const matrix=new THREE.Matrix4(),position=new THREE.Vector3();
    positions.forEach((value,index)=>{
      matrix.compose(position.fromArray(value),prototype.quaternion,prototype.scale);holes.setMatrixAt(index,matrix);
    });
    holes.instanceMatrix.needsUpdate=true;tools.add(holes);
  }
  for(let i=0;i<6;i++){
    const x=-.23+i*.09;rod([x,1.64,.07],[x,1.91,.07],.008,metal,tools);
    cyl(.022,.022,.12,x,1.92,.07,mat('tool'+i,['#b4463c','#d2a32c','#426b62'][i%3]),tools);
  }
  for(const x of [-.2,0,.2])box(.14,.14,.12,x,.58,.09,trim,tools);
  // White wardrobe with independently hinged doors, H2C, AMS pair and TPU feeder.
  const wardrobe=group('printerWardrobe');
  for(const x of [-.5,.5])box(.045,2.35,.65,x,1.175,0,trim,wardrobe);
  box(1.04,2.35,.025,0,1.175,-.31,trim,wardrobe);
  for(const y of [.06,.4,.73,1.8,2.34])box(1.04,.035,.65,0,y,0,trim,wardrobe);
  // Open-front shell: activity belongs inside the printer, not on its glass.
  box(.55,.9,.025,.12,1.2,-.235,black,wardrobe);
  for(const x of [-.143,.383])box(.025,.9,.51,x,1.2,.01,black,wardrobe);
  for(const y of [.762,1.638])box(.55,.025,.51,.12,y,.01,black,wardrobe);
  box(.47,.7,.008,.12,1.17,.27,mat('printerGlass','#26332f',{metalness:.2,roughness:.22,transparent:true,opacity:.32,depthWrite:false}),wardrobe);
  const h2cHead=box(.08,.07,.07,.12,1.32,.19,metal,wardrobe);
  box(.16,.075,.015,-.03,1.58,.275,mat('printerDisplay','#516b68'),wardrobe);
  box(.11,.23,.22,-.23,1.52,.04,black,wardrobe);
  const tpu=cyl(.12,.12,.055,-.24,1.68,.04,black,wardrobe);tpu.rotation.z=Math.PI/2;
  for(const x of [-.25,.25]){
    box(.43,.23,.37,x,1.94,0,mat('amsBody','#4a5250'),wardrobe);
    for(let i=0;i<4;i++)box(.065,.13,.012,x-.14+i*.094,1.94,.193,mat('amsWindow','#26302d'),wardrobe);
  }
  const doors=[];
  for(const x of [-.47,.47]){
    const panel=new THREE.Group();panel.position.set(x,0,.32);panel.rotation.y=x<0?-1:1;wardrobe.add(panel);
    panel.name=x<0?'wardrobeDoorLeft':'wardrobeDoorRight';doors.push(panel);
    const centre=x<0?.235:-.235;box(.47,2.3,.028,centre,1.19,0,trim,panel);
    for(const y of [.55,1.3,2.02])box(.36,.5,.012,centre,y,.02,mat('wardrobeInset','#e1ddd2'),panel);
    cyl(.009,.009,.12,x<0?.41:-.41,1.15,.045,metal,panel);
  }
  let angle=0,target=0,last=null;wardrobe.userData.door='closed';
  const pose=()=>{doors[0].rotation.y=angle===0?0:-angle;doors[1].rotation.y=angle;};pose();
  const wardrobeControl={
    root:wardrobe,
    setDoor(value,{immediate=false}={}){
      if(!['open','closed'].includes(value))throw new TypeError('Invalid wardrobe door state');
      wardrobe.userData.door=value;target=value==='open'?1.35:0;
      if(immediate){angle=target;pose();}
    },
    animate(seconds){
      if(!Number.isFinite(seconds))throw new TypeError('Finite animation time required');
      const elapsed=last===null?0:Math.max(0,Math.min(.1,seconds-last));last=seconds;
      angle+=(target-angle)*(1-Math.exp(-elapsed*5));
      if(Math.abs(target-angle)<.0001)angle=target;
      pose();
    }
  };
  wardrobeControl.setDoor('closed',{immediate:true});
  return { led, wardrobe:wardrobeControl, printerAnchors:{a1:{root:a1,head:a1Head},h2c:{root:wardrobe,head:h2cHead}}, cheerlights:{material:cheerMaterial,mesh:cheerStrip,light:cheerLight} };
}
