// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
const canvas=document.querySelector('#sphere'),video=document.querySelector('#video');
const status=document.querySelector('#status'),play=document.querySelector('#play'),mute=document.querySelector('#mute');
try {
  const renderer=new THREE.WebGLRenderer({canvas,antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.7));
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(72,1,.001,100);
  camera.position.set(0,0,.01);
  const texture=new THREE.VideoTexture(video);texture.colorSpace=THREE.SRGBColorSpace;
  const geometry=new THREE.SphereGeometry(30,64,40);geometry.scale(-1,1,1);
  const material=new THREE.MeshBasicMaterial({map:texture});scene.add(new THREE.Mesh(geometry,material));
  const controls=new OrbitControls(camera,canvas);controls.enableZoom=false;controls.enablePan=false;controls.rotateSpeed=-.35;
  controls.minDistance=.01;controls.maxDistance=.01;controls.enableDamping=true;
  const resize=new ResizeObserver(()=>{const {width,height}=canvas.parentElement.getBoundingClientRect();renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();});resize.observe(canvas.parentElement);
  function turn(dx,dy){const s=new THREE.Spherical().setFromVector3(camera.position);s.theta-=dx;s.phi=THREE.MathUtils.clamp(s.phi-dy,.02,Math.PI-.02);camera.position.setFromSpherical(s);controls.update();}
  for(const [id,dx,dy] of [['left',-.5,0],['right',.5,0],['up',0,-.3],['down',0,.3]])document.querySelector('#'+id).onclick=()=>turn(dx,dy);
  canvas.addEventListener('keydown',event=>{
    const directions={ArrowLeft:[-.12,0],ArrowRight:[.12,0],ArrowUp:[0,-.1],ArrowDown:[0,.1]};
    if(!directions[event.key])return;event.preventDefault();
    turn(...directions[event.key]);
  });
  let animation;const frame=()=>{animation=requestAnimationFrame(frame);controls.update();renderer.render(scene,camera);};frame();
  play.onclick=async()=>{try{video.muted=false;await video.play();play.hidden=true;mute.hidden=false;status.textContent='Original music · drag to explore the full sphere';canvas.focus();}catch(error){status.textContent=`Playback could not start: ${error.message}`;}};
  mute.onclick=()=>{video.muted=!video.muted;mute.setAttribute('aria-pressed',String(video.muted));mute.textContent=video.muted?'Unmute':'Mute';};
  video.addEventListener('error',()=>{status.textContent='The local trial video is unavailable. Rebuild the trial before starting this viewer.';});
  video.addEventListener('loadeddata',()=>{status.textContent='A quiet room, all around you';},{once:true});
  window.addEventListener('pagehide',()=>{cancelAnimationFrame(animation);resize.disconnect();video.pause();controls.dispose();texture.dispose();geometry.dispose();material.dispose();renderer.dispose();},{once:true});
} catch(error){status.textContent=`The 360-degree viewer could not start: ${error.message}`;play.disabled=true;}
