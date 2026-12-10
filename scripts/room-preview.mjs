// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Model-only preview: no encoder, HA credentials, device controls or public bind.
import http from 'node:http';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {makeCheerLightsFeed} from '../cheerlights.mjs';

const port=Number(process.env.PORT??8787);
const until=Date.parse(process.env.STOP_AT??'');
if(!Number.isInteger(port)||port<1024||port>65535||!Number.isFinite(until)||until<=Date.now())
  throw new Error('Provide valid PORT and future STOP_AT within approved coverage');
const files=new Map([
  ['/','room3d.html'],['/explore/','room3d.html'],['/room3d.html','room3d.html'],
  ...['room3d.css','room3d.bundle.js','room3d.bundle.js.LEGAL.txt','THIRD_PARTY_NOTICES.txt'].map(name=>['/'+name,name])
]);
const mime=name=>name.endsWith('.html')?'text/html; charset=utf-8':name.endsWith('.css')?'text/css; charset=utf-8':name.endsWith('.js')?'text/javascript; charset=utf-8':'text/plain; charset=utf-8';
const feed=makeCheerLightsFeed();
const server=http.createServer(async(req,res)=>{
  const send=(status,body,type='text/plain; charset=utf-8')=>{
    res.writeHead(status,{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
      'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'"});
    res.end(req.method==='HEAD'?undefined:body);
  };
  if(Date.now()>=until)return send(503,'Preview ended');
  if(req.headers.host!==`127.0.0.1:${port}`&&req.headers.host!==`localhost:${port}`)return send(403,'Not permitted');
  if(req.headers['sec-fetch-site']==='cross-site'||req.headers.origin&&req.headers.origin!==`http://${req.headers.host}`)return send(403,'Not permitted');
  if(!['GET','HEAD'].includes(req.method))return send(405,'Read-only preview');
  try{
    const url=new URL(req.url,`http://127.0.0.1:${port}`);
    if(url.pathname==='/api/cheerlights')return send(200,JSON.stringify(await feed()),'application/json');
    const name=files.get(url.pathname);
    if(!name)return send(404,'Not found');
    send(200,await readFile(new URL('../public/'+name,import.meta.url)),mime(name));
  }catch{return send(503,'Preview unavailable');}
});
const stop=()=>{clearTimeout(timer);server.close();server.closeAllConnections();};
const timer=setTimeout(stop,until-Date.now());
process.on('SIGINT',stop);process.on('SIGTERM',stop);
server.on('error',error=>{clearTimeout(timer);console.error(error.message);process.exitCode=1;});
server.listen(port,'127.0.0.1',()=>console.log(JSON.stringify({preview:`http://127.0.0.1:${port}/explore/`,encoder:false,stop_at:new Date(until).toISOString()})));
