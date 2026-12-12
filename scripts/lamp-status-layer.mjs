// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Diagnostic-only instrumentation; never rebuilds or overwrites the live bundle.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

export function withLampStatusLayer(bundle,expectedScene,{floatRegion=false,cubeRegion=false,sampleMap=false}={}){
  assert.ok(Buffer.isBuffer(bundle),'Frozen bundle bytes required');
  assert.match(expectedScene,/^[0-9a-f]{64}$/,'Exact source digest required');
  assert.equal(createHash('sha256').update(bundle).digest('hex'),expectedScene,'Frozen bundle changed');
  assert.equal(typeof floatRegion,'boolean');
  assert.ok(typeof cubeRegion==='boolean'&&!(cubeRegion&&floatRegion),'Choose one region format');
  assert.ok(typeof sampleMap==='boolean'&&(!sampleMap||floatRegion),'Sampling map needs float region');
  const source=bundle.toString('utf8');
  assert.deepEqual(Buffer.from(source),bundle,'UTF-8 source required');
  const marker='const layers = {';
  assert.equal(source.split(marker).length,2,'One exact offline layer table required');
  assert.ok(source.includes('const lampStatus = new Sprite('),'Expected status sprite required');
  let instrumented=source.replace(marker,marker+' lampStatus: [lampStatus],');
  if(cubeRegion){
    const renderMarker='render({ readPixels = false, readLinearPixels = false } = {}) {';
    const linearMarker='const linearResult = (pixels) => {';
    assert.equal(source.split(renderMarker).length,2,'Exact panorama renderer required');
    assert.equal(source.split(linearMarker).length,2,'Exact linear exporter required');
    instrumented=instrumented.replace(renderMarker,`readStatusCube() {
      if(faceSize!==1024)throw Error('Exact cube required');
      const pixels=new Uint16Array(210*90*4);
      renderer2.readRenderTargetPixels(cube,300,420,210,90,pixels,5);
      return pixels;
    },`+renderMarker);
    instrumented=instrumented.replace(linearMarker,linearMarker+`
      const samples=panorama.readStatusCube();
      const outputBytes=new Uint8Array(samples.length*2),outputView=new DataView(outputBytes.buffer);
      for(let index=0;index<samples.length;index++)outputView.setUint16(index*2,samples[index],true);
      let cubeEncoded='';for(let index=0;index<outputBytes.length;index+=16384)
        cubeEncoded+=String.fromCharCode(...outputBytes.subarray(index,index+16384));
      return {x:300,y:420,width:210,height:90,face:5,exposure:renderer.toneMappingExposure,
        format:'cube-region-rgba16le',rgba16:btoa(cubeEncoded)};
    `);
  }
  if(floatRegion){
    const linearMarker='const linearResult = (pixels) => {';
    assert.equal(source.split(linearMarker).length,2,'One exact linear export required');
    instrumented=instrumented.replace(linearMarker,linearMarker+`
      // Offline float32 region only: avoid a full-frame response beyond the
      // existing capture pipe bound. No camera, shader or geometry change.
      const region={x:970,y:488,width:106,height:33};
      if(profile.width!==1920||profile.height!==1080)throw Error('Exact sphere required');
      const regionBytes=new Uint8Array(region.width*region.height*4*4);
      const regionView=new DataView(regionBytes.buffer);
      let output=0;
      for(let y=region.y;y<region.y+region.height;y++)
        for(let x=region.x;x<region.x+region.width;x++)
          for(let channel=0;channel<4;channel++){
            regionView.setFloat32(output,pixels[(y*profile.width+x)*4+channel],true);output+=4;
          }
      let encoded='';for(let i=0;i<regionBytes.length;i+=16384)
        encoded+=String.fromCharCode(...regionBytes.subarray(i,i+16384));
      return {...region,exposure:renderer.toneMappingExposure,
        format:'linear-premultiplied-rgba32le',rgba32:btoa(encoded)};
    `);
  }
  if(sampleMap){
    const renderMarker='render({ readPixels = false, readLinearPixels = false } = {}) {';
    assert.equal(source.split(renderMarker).length,2,'Exact panorama renderer required');
    instrumented=instrumented.replace(renderMarker,`readStatusWeights() {
      if(faceSize!==1024||!linearTarget)throw Error('Exact initialized panorama required');
      const previousMaterial=quad.material;
      const pattern=new ShaderMaterial({toneMapped:false,depthTest:false,depthWrite:false,
        vertexShader:material.vertexShader,
        fragmentShader:'void main(){float x=mod(floor(gl_FragCoord.x),2.0);float y=mod(floor(gl_FragCoord.y),2.0);gl_FragColor=vec4((1.0-x)*(1.0-y),x*(1.0-y),(1.0-x)*y,x*y);}'});
      try {
        quad.material=pattern;renderer2.setRenderTarget(cube,5);renderer2.render(screen,camera);
        quad.material=linearMaterial;renderer2.setRenderTarget(linearTarget);renderer2.render(screen,camera);
        const pixels=new Float32Array(width*height*4),upright=new Float32Array(pixels.length);
        renderer2.readRenderTargetPixels(linearTarget,0,0,width,height,pixels);
        for(let y=0;y<height;y++)upright.set(pixels.subarray((height-1-y)*width*4,(height-y)*width*4),y*width*4);
        return upright;
      } finally {quad.material=previousMaterial;renderer2.setRenderTarget(null);pattern.dispose();}
    },`+renderMarker);
    const linearMarker='const linearResult = (pixels) => {';
    instrumented=instrumented.replace(linearMarker,linearMarker+'pixels=panorama.readStatusWeights();');
  }
  return Buffer.from(instrumented);
}
