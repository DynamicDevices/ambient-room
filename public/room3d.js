// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler's CheerLights Live / Dial-Up Dusk. Original photo-referenced model; no source photos embedded.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { makeSoundtrack } from './room-audio.js';
import { makePanorama } from './room-panorama.js';
import { createPreviewState, setPreviewValue } from './room-state.js';
import { placeRoomObject } from './room-layout.js';
import { addWorkshop } from './room-workshop.js';

const canvas = document.querySelector('#room');
const wrap = document.querySelector('#canvas-wrap');
const failure = document.querySelector('#failure');
const captureMode = new URLSearchParams(location.search).get('capture') === 'panorama';
const capturePreview = captureMode && new URLSearchParams(location.search).get('quality') === 'preview';
let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false }); }
catch { failure.hidden = false; failure.textContent = 'This browser could not start WebGL. Try Chrome with hardware acceleration enabled. The original 2D stream is still available from the link above.'; document.querySelector('#scene-status').textContent = '3D unavailable'; }
if (renderer) initialise();

function initialise() {
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
  renderer.shadowMap.enabled = !capturePreview; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.32;
  const scene = new THREE.Scene(); scene.background = new THREE.Color('#303641');
  const camera = new THREE.PerspectiveCamera(43, 1, .05, 100);
  camera.rotation.order = 'YXZ';
  const orbit = new OrbitControls(camera, canvas);
  orbit.enableDamping = true; orbit.dampingFactor = .08; orbit.minDistance = 3.8; orbit.maxDistance = 13;
  orbit.maxPolarAngle = Math.PI * .48; orbit.minPolarAngle = .18; orbit.target.set(0, .9, -.1);
  const room = new THREE.Group(); scene.add(room);
  const materials = {};
  function mat(name, color, options = {}) {
    if (!materials[name]) materials[name] = new THREE.MeshStandardMaterial({ color, roughness: .8, ...options });
    return materials[name];
  }
  const wall = mat('wall', '#d2c9b5'), trim = mat('trim', '#eee7db'), wood = mat('wood', '#a88159');
  const black = mat('black', '#262d36', {roughness:.5}), metal = mat('metal', '#5b626b', {metalness:.5,roughness:.4});
  const fabric = mat('fabric', '#92989a'), cushion = mat('cushion', '#b6b9b2'), darkCushion = mat('darkCushion', '#555e60');
  const screen = mat('screen', '#152b40', {emissive:'#315b7a',emissiveIntensity:.65,roughness:.4});
  const bulb = mat('bulb', '#ffe4b2', {emissive:'#ffd699',emissiveIntensity:1.5});
  const deskBulb = mat('deskBulb', '#def5ff', {emissive:'#b1dfff',emissiveIntensity:1.8});
  function box(w,h,d,x,y,z,material,parent=room) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w,h,d),material); mesh.position.set(x,y,z);
    mesh.castShadow = true; mesh.receiveShadow = true; parent.add(mesh); return mesh;
  }
  function roundBox(w,h,d,r,x,y,z,material,parent=room) {
    // Bevelled silhouette made from an extruded rounded rectangle, no imported assets.
    r = Math.min(r, w/2, h/2);
    const shape = new THREE.Shape();
    shape.moveTo(-w/2+r,-h/2); shape.lineTo(w/2-r,-h/2); shape.quadraticCurveTo(w/2,-h/2,w/2,-h/2+r);
    shape.lineTo(w/2,h/2-r); shape.quadraticCurveTo(w/2,h/2,w/2-r,h/2);
    shape.lineTo(-w/2+r,h/2); shape.quadraticCurveTo(-w/2,h/2,-w/2,h/2-r);
    shape.lineTo(-w/2,-h/2+r); shape.quadraticCurveTo(-w/2,-h/2,-w/2+r,-h/2);
    const geometry = new THREE.ExtrudeGeometry(shape,{depth:d,bevelEnabled:true,bevelSegments:2,steps:1,bevelSize:.025,bevelThickness:.025,curveSegments:4});
    geometry.translate(0,0,-d/2); const mesh = new THREE.Mesh(geometry,material);
    mesh.position.set(x,y,z); mesh.castShadow=true; mesh.receiveShadow=true; parent.add(mesh); return mesh;
  }
  function cyl(rt,rb,h,x,y,z,material,parent=room,segments=20) {
    const mesh=new THREE.Mesh(new THREE.CylinderGeometry(rt,rb,h,segments),material);mesh.position.set(x,y,z);mesh.castShadow=true;mesh.receiveShadow=true;parent.add(mesh);return mesh;
  }
  function sphere(r,x,y,z,material,parent=room) {
    const mesh=new THREE.Mesh(new THREE.SphereGeometry(r,16,12),material);mesh.position.set(x,y,z);mesh.castShadow=true;parent.add(mesh);return mesh;
  }
  function rod(a,b,r,material,parent=room) {
    const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b),delta=end.clone().sub(start);
    const mesh=cyl(r,r,delta.length(),0,0,0,material,parent,10); mesh.position.copy(start.add(end).multiplyScalar(.5));
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize());return mesh;
  }
  function wallBetween(a,b,height,material=wall,parent=room) {
    const dx=b[0]-a[0],dz=b[1]-a[1]; const mesh=box(Math.hypot(dx,dz),height,.12,(a[0]+b[0])/2,height/2,(a[1]+b[1])/2,material,parent);
    mesh.rotation.y=-Math.atan2(dz,dx); return mesh;
  }
  // Approximate footprint, with a three-sided bay at the rear.
  const footprint=new THREE.Shape();
  [[-2.25,2.4],[2.25,2.4],[2.25,-2.05],[1.45,-2.05],[.95,-2.65],[-.95,-2.65],[-1.45,-2.05],[-2.25,-2.05]].forEach(([x,z],i)=>i?footprint.lineTo(x,-z):footprint.moveTo(x,-z));
  footprint.closePath();
  const floor=new THREE.Mesh(new THREE.ShapeGeometry(footprint),mat('carpet','#a69c89'));floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;room.add(floor);
  box(4.62,.16,4.6,0,-.10,.15,mat('base','#66635c'));
  // Tiny deterministic flecks suggest carpet without loading a photograph.
  const points=[];let seed=47;const rand=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;};
  for(let i=0;i<1900;i++)points.push((rand()-.5)*4.42,.006,(rand()-.5)*4.35+.15);
  const carpetGeometry=new THREE.BufferGeometry();carpetGeometry.setAttribute('position',new THREE.Float32BufferAttribute(points,3));
  room.add(new THREE.Points(carpetGeometry,new THREE.PointsMaterial({color:'#c1b6a0',size:.013,transparent:true,opacity:.32})));
  const leftWall=wallBetween([-2.25,2.4],[-2.25,-2.05],2.65);
  const rightWall=wallBetween([2.25,-2.05],[2.25,2.4],2.65);
  const frontWall=new THREE.Group();room.add(frontWall);
  // Keep the guest-couch backdrop visible from inside. Its exterior face is
  // culled so it does not block the outside dollhouse camera.
  const guestWall=new THREE.Mesh(new THREE.PlaneGeometry(2.9,2.65),wall);
  guestWall.position.set(-.8,1.325,2.4);guestWall.rotation.y=Math.PI;guestWall.receiveShadow=true;room.add(guestWall);
  box(2.9,.13,.045,-.8,.09,2.35,trim);
  box(.6,2.65,.12,1.95,1.325,2.4,wall,frontWall);
  box(1,.46,.12,1.15,2.42,2.4,wall,frontWall);
  const door=box(.9,2.12,.06,1.15,1.06,2.35,trim,frontWall);
  for(const yy of [.62,1.57]) box(.66,.65,.025,1.15,yy,2.30,mat('doorInset','#d9d4c8'),frontWall);
  sphere(.035,.82,1.03,2.26,metal,frontWall);
  // Rear wall sides, cornice and skirting.
  wallBetween([-2.25,-2.05],[-1.45,-2.05],2.65); wallBetween([1.45,-2.05],[2.25,-2.05],2.65);
  const bays=[[[-1.45,-2.05],[-.95,-2.65]],[[-.95,-2.65],[.95,-2.65]],[[.95,-2.65],[1.45,-2.05]]];
  const glass=mat('glass','#697e95',{emissive:'#3c4f70',emissiveIntensity:.5,roughness:.35});
  const blindMat=mat('blinds','#c6c7bf',{side:THREE.DoubleSide});
  for(const [a,b] of bays) {
    const group=new THREE.Group();group.position.set((a[0]+b[0])/2,0,(a[1]+b[1])/2);group.rotation.y=-Math.atan2(b[1]-a[1],b[0]-a[0]);room.add(group);
    const w=Math.hypot(b[0]-a[0],b[1]-a[1]);
    box(w,.63,.12,0,.315,0,wall,group);box(w,.22,.12,0,2.54,0,wall,group);
    box(w-.09,1.75,.035,0,1.52,-.035,glass,group);
    for(const x of [-w/2+.035,w/2-.035])box(.065,1.86,.13,x,1.52,.025,trim,group);
    box(w,.065,.16,0,2.42,.035,trim,group);box(w,.075,.22,0,.65,.09,trim,group);
    const n=Math.max(5,Math.round(w/.12));
    for(let i=0;i<n;i++) {const blade=box(.047,1.65,.016,-w/2+.08+i*(w-.16)/(n-1),1.53,.08,blindMat,group);blade.rotation.y=.28;}
    rod([-w/2+.08,.82,.16],[w/2-.08,.82,.16],.007,trim,group);
  }
  box(1.7,.53,.12,0,.32,-2.48,trim);
  for(let i=0;i<24;i++)box(.022,.44,.03,-.79+i*.068,.32,-2.397,mat('radiatorLines','#b4b5ac'));
  cyl(.035,.035,.15,.92,.3,-2.45,metal);
  // A decorative round object on the sill, as in the photos.
  sphere(.15,0,.83,-2.48,mat('sillOrb','#795345',{roughness:.5}));
  box(.045,.13,4.35,-2.18,.09,.16,trim);
  const rightSkirting=box(.045,.13,4.35,2.18,.09,.16,trim);
  box(.09,.09,4.35,-2.18,2.57,.16,trim);
  const rightTopTrim=box(.09,.09,4.35,2.18,2.57,.16,trim);
  // Sofa along the right wall, rotated as a complete object.
  const sofa=placeRoomObject(new THREE.Group(),'workingCouch');room.add(sofa);
  for(const x of [-.9,.9])for(const z of [-.28,.28])cyl(.045,.04,.16,x,.08,z,black,sofa);
  roundBox(2.35,.33,.9,.09,0,.3,0,fabric,sofa);
  roundBox(2.3,.62,.22,.1,0,.72,.36,fabric,sofa);
  for(const x of [-1.12,1.12])roundBox(.19,.62,.92,.06,x,.51,0,cushion,sofa);
  for(const x of [-.7,0,.7])roundBox(.65,.16,.66,.07,x,.54,-.06,cushion,sofa);
  const pillow1=roundBox(.48,.43,.16,.07,-.65,.81,.19,cushion,sofa);pillow1.rotation.z=.12;
  const pillow2=roundBox(.43,.43,.18,.07,.45,.81,.15,darkCushion,sofa);pillow2.rotation.z=-.16;
  // A folded throw, with understated bands.
  box(.6,.04,.64,-.25,.65,-.08,mat('throw','#c9c6bc'),sofa);
  for(let i=0;i<5;i++)box(.012,.006,.64,-.5+i*.11,.675,-.08,mat('throwStripe','#a9aaa5'),sofa);
  const guestSofa=placeRoomObject(sofa.clone(true),'guestCouch');guestSofa.scale.x=.8;room.add(guestSofa);
  box(1.85,.72,.11,-.1,.79,2.29,trim);
  for(let i=0;i<25;i++)box(.018,.63,.018,-.95+i*.071,.79,2.225,mat('radiatorLines','#b4b5ac'));
  // Curved floor lamp behind the sofa's bay end.
  cyl(.23,.25,.045,1.77,.035,-1.55,black);
  const curve=new THREE.CatmullRomCurve3([new THREE.Vector3(1.77,.08,-1.55),new THREE.Vector3(1.78,1.65,-1.55),new THREE.Vector3(1.55,2.1,-1.5),new THREE.Vector3(1.03,2.18,-1.42),new THREE.Vector3(.84,2.06,-1.35)]);
  const stem=new THREE.Mesh(new THREE.TubeGeometry(curve,36,.015,8,false),metal);room.add(stem);
  const shade=cyl(.24,.30,.32,.84,1.94,-1.35,mat('shade','#eee1c6',{side:THREE.DoubleSide,emissive:'#ffc77f',emissiveIntensity:.17}));
  cyl(.27,.27,.012,.84,1.78,-1.35,bulb);
  const floorLight=new THREE.PointLight('#ffd29a',12,5,2);floorLight.position.set(.84,1.78,-1.35);floorLight.castShadow=true;floorLight.shadow.mapSize.set(512,512);room.add(floorLight);
  // Desk at the left of the bay.
  const benchWood=mat('benchWood','#795638');
  const desk=placeRoomObject(new THREE.Group(),'solderingDesk');room.add(desk);
  box(1.45,.065,.68,0,.76,0,benchWood,desk);
  for(const x of [-.63,.63])for(const z of [-.25,.25])box(.045,.72,.045,x,.36,z,black,desk);
  box(.73,.009,.38,-.04,.8,-.04,mat('solderMat','#278bb8'),desk);
  for(let i=0;i<6;i++)box(.085,.006,.06,-.31+i*.107,.808,.1,mat('matGrooves','#57b6d6'),desk);
  box(.83,.03,.23,0,.89,-.2,benchWood,desk);
  for(const x of [-.35,.35])box(.025,.1,.19,x,.83,-.2,black,desk);
  box(.64,.39,.035,0,1.22,-.22,black,desk);box(.59,.34,.008,0,1.22,-.195,screen,desk);
  box(.035,.15,.035,0,.96,-.22,metal,desk);box(.26,.018,.14,0,.905,-.2,black,desk);
  box(.34,.018,.11,0,.81,-.13,mat('keyboard','#777e82'),desk);
  for(let i=0;i<10;i++)box(.014,.003,.075,-.145+i*.031,.822,-.13,trim,desk);
  sphere(.035,.3,.82,-.12,black,desk).scale.set(.8,.45,1.2);
  // Generic monitor graphics, never copied from the photographed screens.
  const benchText=new THREE.Group();desk.add(benchText);
  for(let i=0;i<5;i++)box(.18+(i%3)*.06,.008,.003,-.08,1.32-i*.047,-.189,mat('screenText','#83c5c0',{emissive:'#83c5c0',emissiveIntensity:.5}),benchText);
  // Small box, mug and desk lamp.
  box(.13,.21,.16,.52,.9,.16,mat('deskBox','#b58f68'),desk);
  cyl(.05,.045,.11,-.48,.85,-.12,mat('mug','#b9cac8'),desk);
  cyl(.1,.1,.02,-.58,.81,.21,black,desk);rod([-.58,.81,.21],[-.58,1.46,.21],.014,metal,desk);
  rod([-.58,1.46,.21],[-.32,1.53,.19],.012,metal,desk);box(.3,.028,.08,-.32,1.53,.19,deskBulb,desk);
  const taskLight=new THREE.PointLight('#ffd99f',5,3,2);taskLight.position.set(-1.55,1.4,-.4);room.add(taskLight);
  // Office chair, facing the desk.
  const chair=placeRoomObject(new THREE.Group(),'gamingChair');room.add(chair);
  cyl(.032,.032,.42,0,.28,0,metal,chair);
  for(let i=0;i<5;i++){const angle=i/5*Math.PI*2;const x=Math.sin(angle)*.32,z=Math.cos(angle)*.32;rod([0,.12,0],[x,.08,z],.022,black,chair);sphere(.045,x,.05,z,black,chair);}
  roundBox(.51,.11,.5,.06,0,.56,0,black,chair);
  roundBox(.47,.73,.11,.12,0,.97,.22,mat('chairFabric','#3c444c'),chair);
  roundBox(.3,.2,.12,.08,0,1.35,.22,black,chair);
  for(const x of [-.31,.31]){box(.04,.25,.04,x,.67,.04,metal,chair);box(.08,.04,.31,x,.81,.02,black,chair);}
  const {led}=addWorkshop({room,box,cyl,rod,sphere,mat,black,trim,metal,screen});
  // A small woven stool near the radiator.
  box(.45,.045,.4,-1.03,.43,-1.82,wood);
  for(const x of [-1.22,-.84])for(const z of [-1.98,-1.66])rod([x,.42,z],[x,.02,z],.02,wood);
  for(let i=0;i<9;i++)box(.018,.006,.38,-1.2+i*.043,.457,-1.82,mat('stoolWeave','#c2a57a'));
  // White guest desk stays beside the rear-wall couch, leaving the central path.
  const table=placeRoomObject(new THREE.Group(),'guestDesk');room.add(table);
  box(1.22,.55,.69,0,.32,0,trim,table);box(1.28,.04,.74,0,.615,0,mat('tableTop','#f2eee5'),table);
  box(.006,.45,.012,0,.32,.35,mat('tableSeam','#b9b8b1'),table);
  roundBox(.35,.07,.2,.04,-.29,.67,-.08,mat('case','#1d2b3f'),table);
  // Wooden working desk is distinct from the white guest desk.
  const workDesk=placeRoomObject(new THREE.Group(),'workingDesk');room.add(workDesk);
  box(1.22,.065,.64,0,.61,0,wood,workDesk);
  for(const x of [-.52,.52])for(const z of [-.24,.24])box(.065,.58,.065,x,.29,z,wood,workDesk);
  box(1.06,.055,.45,0,.22,0,wood,workDesk);
  const workingScreen=mat('workingScreen','#152b40',{emissive:'#315b7a',emissiveIntensity:.65,roughness:.4});
  const laptop=new THREE.Group();laptop.position.set(-.26,.65,.08);laptop.rotation.y=-.12;workDesk.add(laptop);
  box(.38,.018,.26,0,.01,0,metal,laptop);
  const lid=new THREE.Group();lid.position.set(0,.02,-.12);lid.rotation.x=-.19;laptop.add(lid);
  box(.38,.25,.015,0,.125,0,black,lid);box(.34,.21,.004,0,.125,.01,workingScreen,lid);
  rod([.38,.66,-.24],[.38,.9,-.24],.025,black,workDesk);
  rod([.38,.9,-.24],[.19,1.09,-.1],.02,black,workDesk);
  box(.61,.36,.027,.19,1.15,-.08,black,workDesk);box(.56,.31,.008,.19,1.15,-.059,workingScreen,workDesk);
  // Small side table and a second warm lamp.
  box(.43,.035,.43,1.78,.53,1.7,wood);for(const x of [1.61,1.95])for(const z of [1.53,1.87])box(.025,.51,.025,x,.255,z,wood);
  sphere(.11,1.78,.67,1.7,mat('tableLampBase','#525e54'));
  const smallShade=cyl(.12,.17,.21,1.78,.89,1.7,mat('smallShade','#e1cfaa',{emissive:'#ffd99f',emissiveIntensity:.25}));
  const smallLight=new THREE.PointLight('#ffd99f',4,3,2);smallLight.position.set(1.78,.87,1.7);room.add(smallLight);
  // Main pendant: an independent light, not a change to daylight/ambient fill.
  cyl(.19,.19,.018,0,2.63,0,trim);
  rod([0,2.63,0],[0,2.43,0],.009,trim);
  cyl(.19,.19,.22,0,2.34,0,mat('ceilingShade','#454953'));
  const ceilingBulb=mat('ceilingBulb','#fff1d4',{emissive:'#fff1d4',emissiveIntensity:1});
  cyl(.17,.17,.012,0,2.225,0,ceilingBulb);
  const ceilingLight=new THREE.PointLight('#fff1d4',7,6,2);ceilingLight.position.set(0,2.2,0);room.add(ceilingLight);
  // Grey rug in front of the sofa.
  const rug=box(1.32,.014,2.05,.92,.012,.2,mat('rug','#c7c3b9'));rug.rotation.y=.02;
  // Lighting: deliberately simulated, not a connection to Home Assistant.
  const ambient=new THREE.HemisphereLight('#a9c5e7','#71665e',2.4);scene.add(ambient);
  const sun=new THREE.DirectionalLight('#f4d8b5',3);sun.position.set(-3,6,-5);sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);
  sun.shadow.camera.left=-5;sun.shadow.camera.right=5;sun.shadow.camera.top=5;sun.shadow.camera.bottom=-5;sun.shadow.normalBias=.035;scene.add(sun);
  const windowGlow=new THREE.PointLight('#b7c8f3',8,7,2);windowGlow.position.set(0,1.7,-2.25);room.add(windowGlow);
  // Soft ground under the cutaway model.
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(200,200),mat('ground','#303641'));ground.rotation.x=-Math.PI/2;ground.position.y=-.20;ground.receiveShadow=true;scene.add(ground);
  let roomState=createPreviewState();
  const state={mode:'overview',hue:'warm'};
  const monitorControls=[['monitor','working'],['bench-monitor','soldering']];
  const lightControls=[['lamp','tall'],['small-lamp','small'],['desk-light','soldering'],['ceiling-light','ceiling']];
  function atmosphere() {
    const night=roomState.outside.time==='night',day=roomState.outside.time==='day';
    ambient.intensity=day?2.8:night?.7:1.8;sun.intensity=day?3.5:night?.12:1.1;windowGlow.intensity=day?14:night?1.8:7;
    glass.color.set(day?'#abc7d4':night?'#24374d':'#7e8ba4');glass.emissive.set(day?'#829cb5':night?'#172d55':'#5f6b9d');
    const color=state.hue==='teal'?'#86dacc':state.hue==='violet'?'#bd9bff':'#ffd09b';
    floorLight.color.set(color);bulb.emissive.set(color);led.emissive.set(color);
    const tall=roomState.lights.tall==='on',small=roomState.lights.small==='on';
    const soldering=roomState.lights.soldering==='on',ceiling=roomState.lights.ceiling==='on';
    floorLight.intensity=tall?12:0;bulb.emissiveIntensity=tall?1.5:0;
    shade.material.emissiveIntensity=tall?.17:0;
    taskLight.intensity=soldering?5:0;deskBulb.emissiveIntensity=soldering?1.8:0;led.emissiveIntensity=soldering?1.5:0;
    smallLight.intensity=small?4:0;smallShade.material.emissiveIntensity=small?.25:0;
    ceilingLight.intensity=ceiling?7:0;ceilingBulb.emissiveIntensity=ceiling?1:0;
    for(const [id,key] of monitorControls){
      const on=!['off','unknown','unavailable'].includes(roomState.monitors[key]);
      const surface=key==='working'?workingScreen:screen;
      surface.emissiveIntensity=on?.65:0;surface.color.set(on?'#152b40':'#14191e');
      if(key==='soldering')benchText.visible=on;
      document.querySelector('#'+id+' strong').textContent=on?'On':'Off';
      document.querySelector('#'+id).setAttribute('aria-pressed',String(on));
    }
    for(const [id,key] of lightControls){
      const on=roomState.lights[key]==='on';
      document.querySelector('#'+id+' strong').textContent=on?'On':'Off';
      document.querySelector('#'+id).setAttribute('aria-pressed',String(on));
    }
  }
  function mode(value) {
    state.mode=value;orbit.enabled=value==='overview';frontWall.visible=value==='inside';rightWall.visible=value==='inside';rightTopTrim.visible=rightWall.visible;rightSkirting.visible=rightWall.visible;
    if(value==='overview'){camera.position.set(6.7,5.9,7.6);camera.fov=43;orbit.target.set(0,.85,-.15);orbit.update();}
    else {camera.position.set(.45,1.32,1.85);camera.fov=72;camera.lookAt(-.15,1.15,-1.5);}
    camera.updateProjectionMatrix();
    document.querySelector('#overview').setAttribute('aria-pressed',String(value==='overview'));
    document.querySelector('#inside').setAttribute('aria-pressed',String(value==='inside'));
    document.querySelector('#camera-help').textContent=value==='overview'?'Drag to orbit · scroll to zoom · arrows to rotate':'Drag to look around · scroll changes field of view · arrows to turn';
  }
  document.querySelector('#overview').onclick=()=>mode('overview');document.querySelector('#inside').onclick=()=>mode('inside');document.querySelector('#reset').onclick=()=>mode(state.mode);
  function zoom(amount){if(state.mode==='inside'){camera.fov=THREE.MathUtils.clamp(camera.fov+amount,35,95);camera.updateProjectionMatrix();}else{camera.position.sub(orbit.target).multiplyScalar(amount>0?1.12:.89).add(orbit.target);orbit.update();}}
  document.querySelector('#zoom-in').onclick=()=>zoom(-6);document.querySelector('#zoom-out').onclick=()=>zoom(6);
  let pointer;
  canvas.addEventListener('pointerdown',event=>{canvas.focus();if(state.mode==='inside'){pointer={id:event.pointerId,x:event.clientX,y:event.clientY};canvas.setPointerCapture(event.pointerId);}});
  canvas.addEventListener('pointermove',event=>{if(state.mode!=='inside'||pointer?.id!==event.pointerId)return;camera.rotation.y-=(event.clientX-pointer.x)*.004;camera.rotation.x=THREE.MathUtils.clamp(camera.rotation.x-(event.clientY-pointer.y)*.003,-1.2,1.2);pointer.x=event.clientX;pointer.y=event.clientY;});
  const stopPointer=()=>{pointer=undefined;};canvas.addEventListener('pointerup',stopPointer);canvas.addEventListener('pointercancel',stopPointer);
  canvas.addEventListener('wheel',event=>{if(state.mode==='inside'){event.preventDefault();zoom(Math.sign(event.deltaY)*3);}},{passive:false});
  canvas.addEventListener('keydown',event=>{
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key))return;event.preventDefault();
    const dx=event.key==='ArrowLeft'?.1:event.key==='ArrowRight'?-.1:0,dy=event.key==='ArrowUp'?.08:event.key==='ArrowDown'?-.08:0;
    if(state.mode==='inside'){camera.rotation.y+=dx;camera.rotation.x=THREE.MathUtils.clamp(camera.rotation.x+dy,-1.2,1.2);}
    else{const offset=camera.position.clone().sub(orbit.target);const spherical=new THREE.Spherical().setFromVector3(offset);spherical.theta+=dx;spherical.phi=THREE.MathUtils.clamp(spherical.phi-dy,.2,1.45);camera.position.copy(orbit.target).add(new THREE.Vector3().setFromSpherical(spherical));orbit.update();}
  });
  for(const [id,key]of lightControls)document.querySelector('#'+id).onclick=()=>{
    roomState=setPreviewValue(roomState,'lights.'+key,roomState.lights[key]==='on'?'off':'on');atmosphere();
  };
  for(const [id,key] of monitorControls)document.querySelector('#'+id).onclick=()=>{
    roomState=setPreviewValue(roomState,'monitors.'+key,roomState.monitors[key]==='off'?'project':'off');atmosphere();
  };
  document.querySelector('#time').onchange=event=>{roomState=setPreviewValue(roomState,'outside.time',event.target.value);atmosphere();};
  document.querySelector('#hue').onchange=event=>{state.hue=event.target.value;atmosphere();};
  const soundtrack=makeSoundtrack();const musicButton=document.querySelector('#music');
  musicButton.onclick=async()=>{
    musicButton.disabled=true;
    try {const playing=await soundtrack.toggle();musicButton.setAttribute('aria-pressed',String(playing));musicButton.textContent=playing?'Pause the tune Ⅱ':'Play the tune ♫';document.querySelector('#audio-status').textContent=playing?'Playing an original 72 BPM synth sketch, locally in this browser.':'Sound paused. Browser playback only—not part of a broadcast.';}
    catch(error){document.querySelector('#audio-status').textContent=`Sound could not start: ${error.message}`;}finally{musicButton.disabled=false;}
  };
  document.querySelector('#volume').oninput=event=>soundtrack.setVolume(Number(event.target.value)/100);
  function resize(){const {width,height}=wrap.getBoundingClientRect();renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();}
  const resizeObserver=new ResizeObserver(resize);
  atmosphere();mode(captureMode?'inside':'overview');
  if(captureMode){
    // Close the dollhouse ceiling for a complete interior sphere. Never expose
    // photographs or a real household screen through the capture path.
    const ceilingMaterial=wall.clone();ceilingMaterial.side=THREE.DoubleSide;
    const ceiling=new THREE.Mesh(floor.geometry.clone(),ceilingMaterial);
    ceiling.rotation.x=-Math.PI/2;ceiling.position.y=2.65;room.add(ceiling);
    document.body.classList.add('panorama-capture');
    const panorama=makePanorama(renderer,scene,capturePreview?{width:1280,height:720,faceSize:128}:{});
    panorama.render();
    document.documentElement.dataset.panorama='ready';
    document.title='Ambient Room · 360-degree frame ready';
    window.addEventListener('pagehide',()=>{panorama.dispose();ceiling.geometry.dispose();ceilingMaterial.dispose();renderer.dispose();},{once:true});
    return;
  }
  resizeObserver.observe(wrap);resize();
  let last=performance.now(),frameCount=0,animation;
  function frame(now){animation=requestAnimationFrame(frame);if(document.hidden)return;if(orbit.enabled)orbit.update();renderer.render(scene,camera);frameCount++;if(now-last>2000){document.querySelector('#frame-rate').textContent=`${Math.round(frameCount*1000/(now-last))} FPS · LOCAL WEBGL`;last=now;frameCount=0;}}
  animation=requestAnimationFrame(frame);
  document.querySelector('#scene-status').textContent='Your room · 3D prototype';
  canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();failure.hidden=false;failure.textContent='The browser lost its graphics context. Reload this page to recover.';});
  window.addEventListener('pagehide',()=>{cancelAnimationFrame(animation);resizeObserver.disconnect();soundtrack.dispose();orbit.dispose();renderer.dispose();},{once:true});
}
