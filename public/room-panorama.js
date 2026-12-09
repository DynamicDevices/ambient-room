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
    uniforms: { panorama: { value: cube.texture } },
    vertexShader: `varying vec2 sphereUV;
      void main() { sphereUV = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: `uniform samplerCube panorama; varying vec2 sphereUV;
      void main() {
        float longitude = (sphereUV.x - 0.5) * 6.28318530718;
        float latitude = (sphereUV.y - 0.5) * 3.14159265359;
        vec3 direction = vec3(sin(longitude) * cos(latitude), sin(latitude), -cos(longitude) * cos(latitude));
        gl_FragColor = textureCube(panorama, direction);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    depthTest: false, depthWrite: false
  });
  const geometry = new THREE.PlaneGeometry(2, 2);
  screen.add(new THREE.Mesh(geometry, material));
  return {
    render() {
      renderer.setPixelRatio(1);
      renderer.setSize(width, height, false);
      capture.update(renderer, scene);
      renderer.setRenderTarget(null);
      renderer.render(screen, camera);
    },
    dispose() { cube.dispose(); geometry.dispose(); material.dispose(); }
  };
}
