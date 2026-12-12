// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {captureChildOptions} from '../scripts/complete-room-light-cycle.mjs';

test('capture exporter owns a separate process group but explicit cancellation still works',
 {timeout:5000,skip:process.platform!=='linux'},async()=>{
  const child=spawn(process.execPath,['--input-type=module','-e',`
    import {readFileSync} from 'node:fs';
    const stat=readFileSync('/proc/self/stat','utf8');
    const pgid=Number(stat.slice(stat.lastIndexOf(')')+2).split(' ')[2]);
    process.on('SIGINT',()=>process.exit(130));
    setInterval(()=>{},1000);
    console.log(JSON.stringify({pid:process.pid,pgid}));
  `],{...captureChildOptions});
  const closed=once(child,'close');
  try{
    const [bytes]=await once(child.stdout,'data'),identity=JSON.parse(bytes.toString());
    const stat=await readFile('/proc/self/stat','utf8');
    const parentGroup=Number(stat.slice(stat.lastIndexOf(')')+2).split(' ')[2]);
    assert.equal(identity.pid,child.pid);assert.equal(identity.pgid,child.pid);
    assert.notEqual(identity.pgid,parentGroup);
    child.kill('SIGINT');const [code,signal]=await closed;
    assert.equal(code,130);assert.equal(signal,null);
  }finally{
    if(child.exitCode===null&&child.signalCode===null){child.kill('SIGTERM');await closed;}
  }
 });
