// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const port=8788,deadline=Date.parse(process.env.STOP_AT || '');
if(!Number.isFinite(deadline)||deadline<=Date.now())throw new Error('An explicit future STOP_AT is required');
const files=new Map([
  ['/', ['public/trial.html','text/html; charset=utf-8']],
  ['/trial.js',['artifacts/trial.bundle.js','text/javascript; charset=utf-8']],
  ['/trial.css',['public/trial.css','text/css; charset=utf-8']],
  ['/trial.mp4',['artifacts/ambient-360-trial.mp4','video/mp4']],
  ['/THIRD_PARTY_NOTICES.txt',['public/THIRD_PARTY_NOTICES.txt','text/plain; charset=utf-8']]
]);
// Read the exact finite output once before listening; no directory traversal or
// arbitrary media paths, no credentials and no external network connections.
const assets=new Map(await Promise.all([...files].map(async([url,[path,type]])=>[url,{data:await readFile(resolve(path)),type}])));
const server=http.createServer((req,res)=>{
  res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Cache-Control','no-store');
  res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'");
  if(req.headers.host!==`127.0.0.1:${port}`&&req.headers.host!==`localhost:${port}`){res.writeHead(403);res.end();return;}
  if(req.headers['sec-fetch-site']==='cross-site'){res.writeHead(403);res.end();return;}
  if(req.headers.origin&&req.headers.origin!==`http://${req.headers.host}`){res.writeHead(403);res.end();return;}
  if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405);res.end();return;}
  let pathname;
  try { pathname=new URL(req.url,`http://127.0.0.1:${port}`).pathname; }
  catch {res.writeHead(400);res.end();return;}
  const asset=assets.get(pathname);
  if(!asset){res.writeHead(404);res.end();return;}
  let start=0,end=asset.data.length-1,code=200;
  if(req.headers.range){
    const match=/^bytes=(\d+)-(\d*)$/.exec(req.headers.range);
    if(!match){res.writeHead(416,{'Content-Range':`bytes */${asset.data.length}`});res.end();return;}
    start=Number(match[1]);end=match[2]?Math.min(Number(match[2]),end):end;
    if(!Number.isSafeInteger(start)||start<0||start>end){res.writeHead(416,{'Content-Range':`bytes */${asset.data.length}`});res.end();return;}
    code=206;res.setHeader('Content-Range',`bytes ${start}-${end}/${asset.data.length}`);
  }
  res.writeHead(code,{'Content-Type':asset.type,'Content-Length':end-start+1,'Accept-Ranges':'bytes'});
  res.end(req.method==='HEAD'?undefined:asset.data.subarray(start,end+1));
});
server.listen(port,'127.0.0.1',()=>console.log(`360-degree trial: http://127.0.0.1:${port}/; stop at ${new Date(deadline).toISOString()}`));
server.on('error',error=>{console.error(error.message);process.exitCode=1;});
const stop=()=>{server.close();server.closeAllConnections();};
process.on('SIGINT',stop);process.on('SIGTERM',stop);
setTimeout(stop,Math.min(deadline-Date.now(),24*3600*1000)).unref();
