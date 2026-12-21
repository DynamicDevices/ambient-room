// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Required portable CI only. No compiler service, renderer or network.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile,mkdtemp,writeFile,mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {boundInput,verifySceneInputs,sceneInputPaths,scenePackageRoot} from './scene-inputs.mjs';
import {createRequire} from 'node:module';
import {primitiveFlags,validPrimitiveCount,LINE_SEGMENTS,LINE_STRIP,LINE_LOOP,SPRITE} from './scene-primitives.mjs';
test('scene inputs are refused when missing or mutated before consumption',async()=>{
 const path=new URL('./scene-inputs.mjs',import.meta.url).pathname,bytes=await readFile(path),sha=createHash('sha256').update(bytes).digest('hex');
 assert.deepEqual(await boundInput(path,{[path]:sha}),bytes);
 await assert.rejects(boundInput(path,{}),/Missing signed input/);
 await assert.rejects(boundInput(path,{[path]:'0'.repeat(64)}),/Changed signed input/);
});
test('export-restricted package manifests are bound without importing package code',async()=>{
 const archive=await mkdtemp(join(tmpdir(),'ambient-scene-exports-ci-'));
 await writeFile(join(archive,'package.json'),'{}');
 const dir=join(archive,'node_modules','three');await mkdir(join(dir,'build'),{recursive:true});
 await writeFile(join(dir,'package.json'),JSON.stringify({name:'three',exports:{'.':'./build/three.cjs'}}));
 await writeFile(join(dir,'build','three.cjs'),'throw Error("package code must not execute");');
 const require=createRequire(join(archive,'package.json'));
 assert.throws(()=>require.resolve('three/package.json'),{code:'ERR_PACKAGE_PATH_NOT_EXPORTED'});
 assert.equal(await scenePackageRoot(require,'three'),dir);
 await assert.rejects(scenePackageRoot(require,'missing-package'),{code:'MODULE_NOT_FOUND'});
});
test('a newly introduced scene module is not silently accepted by a prior closure',async()=>{
 const archive=await mkdtemp(join(tmpdir(),'ambient-scene-input-ci-'));
 await mkdir(join(archive,'public'));await writeFile(join(archive,'package.json'),'{}');
 for(const name of ['three','esbuild','@esbuild/'+process.platform+'-'+process.arch]){
  const dir=join(archive,'node_modules',name);await mkdir(dir,{recursive:true});
  await writeFile(join(dir,'package.json'),JSON.stringify({name,version:'0.0.0',main:'index.js'}));
  await writeFile(join(dir,'index.js'),'throw Error("compiler must not load");');
 }
 const sources=Object.fromEntries((await sceneInputPaths(archive)).map(path=>[path,'a'.repeat(64)]));
 await writeFile(join(archive,'public','new.js'),'throw Error("must not execute");');
 // Missing-set admission precedes hashing, compiler loading and font parsing.
 await assert.rejects(verifySceneInputs(archive,sources),/Missing signed input: .*new\.js/);
});
test('accepted line topologies and billboard sprite are explicit native primitives',()=>{
 assert.equal(primitiveFlags({isMesh:true}),0);
 assert.equal(primitiveFlags({isLine:true,isLineSegments:true}),LINE_SEGMENTS);
 assert.equal(primitiveFlags({isLine:true}),LINE_STRIP);
 assert.equal(primitiveFlags({isLine:true,isLineLoop:true}),LINE_LOOP);
 const sprite={isSprite:true,material:{rotation:0,sizeAttenuation:true},center:{x:.5,y:.5}};
 assert.equal(primitiveFlags(sprite),SPRITE);assert.equal(primitiveFlags({isGroup:true}),null);
 for(const object of [{isPoints:true},{geometry:{}},{isMesh:true,isSkinnedMesh:true},
  {...sprite,material:{rotation:.1}},{...sprite,material:{sizeAttenuation:false}}])assert.throws(()=>primitiveFlags(object));
 for(const [flags,count]of [[0,6],[LINE_SEGMENTS,2],[LINE_STRIP,3],[LINE_LOOP,4],[SPRITE,6]])validPrimitiveCount(flags,count);
 for(const [flags,count]of [[0,2],[LINE_SEGMENTS,3],[LINE_STRIP,1],[LINE_LOOP,0],[SPRITE,4]])assert.throws(()=>validPrimitiveCount(flags,count));
});
