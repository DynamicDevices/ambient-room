// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler's CheerLights Live / Dial-Up Dusk.
import * as THREE from 'three';

// Six genuine scene views -> a normalised longitude/latitude frame, not a
// screenshot of the interactive camera. UVs cover the entire sphere at any
// output resolution; the first YouTube live trial uses its documented 16:9.
export function makePanorama(renderer, scene, { width = 2560, height = 1440, faceSize = 512 } = {}) {
  const cube = new THREE.WebGLCubeRenderTarget(faceSize, {
    type: THREE.HalfFloatType, generateMipmaps: false,
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter
  });
  const capture = new THREE.CubeCamera(.05, 100, cube);
  capture.position.set(.45, 1.32, .45);
  const screen = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const material = new THREE.ShaderMaterial({
    uniforms: { panorama: { value: cube.texture }, opaqueBackground: { value: false } },
    vertexShader: `varying vec2 sphereUV;
      void main() { sphereUV = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: `uniform samplerCube panorama; uniform bool opaqueBackground; varying vec2 sphereUV;
      void main() {
        float longitude = (sphereUV.x - 0.5) * 6.28318530718;
        float latitude = (sphereUV.y - 0.5) * 3.14159265359;
        vec3 direction = vec3(sin(longitude) * cos(latitude), sin(latitude), -cos(longitude) * cos(latitude));
        gl_FragColor = textureCube(panorama, direction);
        if (opaqueBackground) gl_FragColor.a = 1.0;
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    depthTest: false, depthWrite: false
  });
  const geometry = new THREE.PlaneGeometry(2, 2);
  // Ordinary render targets bypass renderer tone mapping/output conversion.
  // This readback shader explicitly matches the room's ACES/sRGB display path
  // and exports straight alpha instead of a black-premultiplied fringe.
  const exportMaterial=new THREE.ShaderMaterial({
    toneMapped:false,depthTest:false,depthWrite:false,
    uniforms:{panorama:{value:cube.texture},toneMappingExposure:{value:renderer.toneMappingExposure},opaqueBackground:{value:false}},
    vertexShader:material.vertexShader,
    fragmentShader:`uniform samplerCube panorama; uniform bool opaqueBackground; varying vec2 sphereUV;
      #include <tonemapping_pars_fragment>
      void main(){
        float longitude=(sphereUV.x-0.5)*6.28318530718;
        float latitude=(sphereUV.y-0.5)*3.14159265359;
        vec3 direction=vec3(sin(longitude)*cos(latitude),sin(latitude),-cos(longitude)*cos(latitude));
        vec4 color=textureCube(panorama,direction);
        if(opaqueBackground)color.a=1.0;
        if(color.a>0.0)color.rgb/=color.a;
        color.rgb=ACESFilmicToneMapping(color.rgb);
        gl_FragColor=sRGBTransferOETF(color);
      }`
  });
  const quad=new THREE.Mesh(geometry,material);screen.add(quad);
  const linearMaterial=new THREE.ShaderMaterial({
    toneMapped:false,depthTest:false,depthWrite:false,
    uniforms:{panorama:{value:cube.texture},opaqueBackground:{value:false}},vertexShader:material.vertexShader,
    fragmentShader:`uniform samplerCube panorama; uniform bool opaqueBackground; varying vec2 sphereUV;
      void main(){
        float longitude=(sphereUV.x-0.5)*6.28318530718;
        float latitude=(sphereUV.y-0.5)*3.14159265359;
        gl_FragColor=textureCube(panorama,vec3(sin(longitude)*cos(latitude),sin(latitude),-cos(longitude)*cos(latitude)));
        if(opaqueBackground)gl_FragColor.a=1.0;
      }`
  });
  let exportTarget,linearTarget;
  return {
    readCubeWeights(face,{x,y,width:w,height:h}){
      if(!linearTarget||![face,x,y,w,h].every(Number.isInteger)||face<0||face>5||x<0||y<0||w<1||h<1||x+w>width||y+h>height)throw new TypeError('Initialized bounded sampling region required');
      const previousMaterial=quad.material,previousTarget=renderer.getRenderTarget();
      const previousOpaque=linearMaterial.uniforms.opaqueBackground.value;
      const pattern=new THREE.ShaderMaterial({toneMapped:false,depthTest:false,depthWrite:false,
        vertexShader:material.vertexShader,
        fragmentShader:'void main(){float x=mod(floor(gl_FragCoord.x),2.0);float y=mod(floor(gl_FragCoord.y),2.0);gl_FragColor=vec4((1.0-x)*(1.0-y),x*(1.0-y),(1.0-x)*y,x*y);}'});
      try{
        quad.material=pattern;renderer.setRenderTarget(cube,face);renderer.render(screen,camera);
        // This is a four-channel interpolation probe, not room coverage.
        // Preserve the fourth one-hot weight instead of forcing alpha to one.
        linearMaterial.uniforms.opaqueBackground.value=false;
        quad.material=linearMaterial;renderer.setRenderTarget(linearTarget);renderer.render(screen,camera);
        const pixels=new Float32Array(w*h*4),upright=new Float32Array(pixels.length);
        renderer.readRenderTargetPixels(linearTarget,x,height-y-h,w,h,pixels);
        for(let row=0;row<h;row++)upright.set(pixels.subarray((h-1-row)*w*4,(h-row)*w*4),row*w*4);
        return upright;
      }finally{linearMaterial.uniforms.opaqueBackground.value=previousOpaque;
        quad.material=previousMaterial;renderer.setRenderTarget(previousTarget);pattern.dispose();}
    },
    readCubeRegion(face,x,y,w,h){
      if(![face,x,y,w,h].every(Number.isInteger)||face<0||face>5||x<0||y<0||w<1||h<1||x+w>faceSize||y+h>faceSize)throw new TypeError('Bounded cube region required');
      const pixels=new Uint16Array(w*h*4);
      renderer.readRenderTargetPixels(cube,x,y,w,h,pixels,face);
      return pixels;
    },
    render({readPixels=false,readLinearPixels=false}={}) {
      renderer.setPixelRatio(1);
      renderer.setSize(width, height, false);
      capture.update(renderer, scene);
      // An opaque colour background already completes the room's RGB. Half-
      // float blending of translucent glass can round coverage down to .9995;
      // do not reinterpret that complete image as a transparent object layer.
      // Null/texture backgrounds keep their sampled coverage and premultiplication.
      const opaqueBackground=scene.background?.isColor===true;
      for(const shader of [material,exportMaterial,linearMaterial])shader.uniforms.opaqueBackground.value=opaqueBackground;
      if(readPixels&&!exportTarget)exportTarget=new THREE.WebGLRenderTarget(width,height,{type:THREE.UnsignedByteType,format:THREE.RGBAFormat});
      if(readLinearPixels&&!linearTarget)linearTarget=new THREE.WebGLRenderTarget(width,height,{type:THREE.FloatType,format:THREE.RGBAFormat,minFilter:THREE.NearestFilter,magFilter:THREE.NearestFilter});
      exportMaterial.uniforms.toneMappingExposure.value=renderer.toneMappingExposure;
      quad.material=readLinearPixels?linearMaterial:readPixels?exportMaterial:material;
      renderer.setRenderTarget(readLinearPixels?linearTarget:readPixels?exportTarget:null);
      renderer.render(screen, camera);
      if(readPixels||readLinearPixels){
        const pixels=readLinearPixels?new Float32Array(width*height*4):new Uint8Array(width*height*4);
        const upright=readLinearPixels?new Float32Array(pixels.length):new Uint8ClampedArray(pixels.length);
        try{
          renderer.readRenderTargetPixels(readLinearPixels?linearTarget:exportTarget,0,0,width,height,pixels);
          for(let y=0;y<height;y++)upright.set(pixels.subarray((height-1-y)*width*4,(height-y)*width*4),y*width*4);
          return upright;
        }finally{renderer.setRenderTarget(null);}
      }
    },
    dispose() { cube.dispose(); geometry.dispose(); material.dispose(); exportMaterial.dispose();linearMaterial.dispose();exportTarget?.dispose();linearTarget?.dispose(); }
  };
}
