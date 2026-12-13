import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,readFile,symlink,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {frozenSamplingSource,samplingBundleBytes} from './monitor-sampling-source.mjs';

async function fixture(work){
  const directory=await mkdtemp(join(tmpdir(),'monitor-source-test-'));
  try{await work(directory);}finally{await rm(directory,{recursive:true});}
}
test('frozen bytes and linked notices remain exact and unchanged',()=>fixture(async dir=>{
  const path=join(dir,'room3d.bundle.js'),bytes=Buffer.from('original bytes // room3d.bundle.js.LEGAL.txt');
  await writeFile(path,bytes);await writeFile(path+'.LEGAL.txt','GPL notice and h/t Hans');
  const result=await frozenSamplingSource(path);
  assert.deepEqual(result.map(row=>row.path),['room3d.bundle.js','room3d.bundle.js.LEGAL.txt']);
  assert.deepEqual(result[0].contents,bytes);assert.deepEqual(await readFile(path),bytes);
  assert.deepEqual(samplingBundleBytes(result),bytes);
  assert.equal(result[1].contents.toString(),'GPL notice and h/t Hans');
}));
test('unlinked frozen source does not invent a notices file',()=>fixture(async dir=>{
  const path=join(dir,'source.js');await writeFile(path,'immutable scene');
  assert.equal((await frozenSamplingSource(path)).length,1);
}));
test('missing linked notices refuse instead of silently dropping licence',()=>fixture(async dir=>{
  const path=join(dir,'source.js');await writeFile(path,'room3d.bundle.js.LEGAL.txt');
  await assert.rejects(frozenSamplingSource(path),/ENOENT/);
}));
test('source symlink refused',()=>fixture(async dir=>{
  const path=join(dir,'source.js');await writeFile(path,'scene');await symlink(path,join(dir,'link.js'));
  await assert.rejects(frozenSamplingSource(join(dir,'link.js')),/ELOOP/);
}));
test('relative source refused',async()=>assert.rejects(frozenSamplingSource('relative.js'),/absolute path/));
test('scene selection accepts build absolute paths and frozen bare filenames',()=>{
  for(const path of ['/build/room3d.bundle.js','room3d.bundle.js'])assert.equal(samplingBundleBytes([{path,contents:Buffer.from('scene')}]).toString(),'scene');
});
test('duplicate bundle output refused',()=>assert.throws(()=>samplingBundleBytes([{path:'room3d.bundle.js',contents:Buffer.from('one')},{path:'/build/room3d.bundle.js',contents:Buffer.from('two')}]),/One exact/));
test('duplicate scene options refuse before opening a browser',()=>{
  const result=spawnSync(process.execPath,['scripts/export-room-monitor-sampling.mjs','unused.json','/tmp','--scene-bundle','/tmp/one','--scene-bundle','/tmp/two'],{cwd:new URL('..',import.meta.url),encoding:'utf8'});
  assert.notEqual(result.status,0);assert.match(result.stderr,/Place --scene-bundle/);
});
