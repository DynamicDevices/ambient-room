// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Freeze and validate the inputs BEFORE loading a compiler or rasterising text.
import assert from 'node:assert/strict';
import {readFile,readdir,lstat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {dirname,join} from 'node:path';
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
export async function scenePackageRoot(require,name){
 try{return dirname(require.resolve(name+'/package.json'));}
 catch(error){if(error.code!=='ERR_PACKAGE_PATH_NOT_EXPORTED')throw error;}
 // Resolve the public entry without importing it. Some packages deliberately
 // hide package.json; locate their own manifest above that resolved entry.
 let directory=dirname(require.resolve(name));
 while(true){
  try{
   const manifest=JSON.parse(await readFile(join(directory,'package.json'),'utf8'));
   if(manifest.name===name)return directory;
  }catch(error){if(error.code!=='ENOENT')throw error;}
  const parent=dirname(directory);assert.notEqual(parent,directory,'Package manifest not found: '+name);directory=parent;
 }
}
export const textureFontPaths=Object.freeze([
 '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
 '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
 '/usr/share/doc/fonts-dejavu-core/copyright',
]);
export async function boundInput(path,sources){
 assert(sources&&/^[a-f0-9]{64}$/.test(sources[path]??''),'Missing signed input: '+path);
 const bytes=await readFile(path);assert.equal(hash(bytes),sources[path],'Changed signed input: '+path);return bytes;
}
export async function sceneInputPaths(archive){
 assert(!process.env.ESBUILD_BINARY_PATH,'No alternate compiler binary');
 const require=createRequire(archive+'/package.json');
 const packages=['esbuild','three','@esbuild/'+process.platform+'-'+process.arch];
 const paths=[archive+'/package.json',...textureFontPaths];
 async function tree(path,jsOnly=false){
  const info=await lstat(path);assert(!info.isSymbolicLink(),'Input trees cannot change through symlinks: '+path);
  if(info.isDirectory())for(const name of (await readdir(path)).sort())await tree(join(path,name),jsOnly);
  else{assert(info.isFile());if(!jsOnly||/\.(js|json)$/.test(path))paths.push(path);}
 }
 await tree(archive+'/public',true);
 for(const name of packages)await tree(await scenePackageRoot(require,name));
 return [...new Set(paths)].sort();
}
export async function freezeSceneInputs(archive){
 const sources={};for(const path of await sceneInputPaths(archive))sources[path]=hash(await readFile(path));return sources;
}
export async function verifySceneInputs(archive,sources){
 const paths=await sceneInputPaths(archive);
 for(const path of paths)assert(sources&&/^[a-f0-9]{64}$/.test(sources[path]??''),'Missing signed input: '+path);
 for(const path of paths)await boundInput(path,sources);
}
