// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {lstatSync,realpathSync} from 'node:fs';
import {resolve,relative,isAbsolute,sep,join} from 'node:path';
export function requireContainedPath(path,directory,{nested=false,future=false}={}){
 assert(typeof path==='string'&&isAbsolute(path)&&resolve(path)===path,'Canonical absolute path required');
 const root=resolve(directory),part=relative(root,path),pieces=part.split(sep);
 assert(part&&part!=='..'&&!part.startsWith('..'+sep)&&!isAbsolute(part),'Path outside admitted directory');
 assert(nested||pieces.length===1,'Direct child required');
 let current=root;
 for(let i=0;i<pieces.length;i++){
  current=join(current,pieces[i]);
  let info;
  try{info=lstatSync(current);}catch(error){
   if(future&&i===pieces.length-1&&error.code==='ENOENT')return path;
   throw error;
  }
  assert(!info.isSymbolicLink(),'Symlink component forbidden');
  if(i<pieces.length-1)assert(info.isDirectory());
 }
 assert(!future,'Future proposal already exists');
 const actual=relative(realpathSync(root),realpathSync(path));
 assert(actual&&actual!=='..'&&!actual.startsWith('..'+sep)&&!isAbsolute(actual));
 return path;
}
