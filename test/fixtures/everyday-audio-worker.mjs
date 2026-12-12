// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {parentPort,workerData} from 'node:worker_threads';
import {readFile} from 'node:fs/promises';
globalThis.self={postMessage:(value,transfer)=>parentPort.postMessage(value,transfer)};
globalThis.fetch=async()=>{
  const bytes=await readFile(new URL('../../public/after-the-workbench.wav',import.meta.url));
  if(workerData?.mode==='corrupt')bytes[100]^=1;
  if(workerData?.mode==='oversized')return new Response(Buffer.concat([bytes,Buffer.from([0])]));
  if(workerData?.mode==='short')return new Response(bytes.subarray(0,100));
  if(workerData?.mode==='http')return new Response('unavailable',{status:503});
  return new Response(bytes);
};
await import('../../public/room-everyday-pcm-worker.js');
parentPort.on('message',data=>self.onmessage({data}));
