// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Finite loopback fixture: never generates or uses a real Cloudflare session.
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,basename,join} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {generateKeyPair,SignJWT} from 'jose';
import {makeHandler} from '../cloudflare/worker.mjs';
import {roomSource} from '../public/room-contract.js';

if(process.argv.length!==3)throw new Error('Provide staged assets directory');
const assets=resolve(process.argv[2]);
const wholeRoom=(await readFile(join(assets,'room3d.html'),'utf8')).includes('name="ambient-live" content="room"');
const fixtureValues={'lights.tall':'on','lights.small':'on','lights.soldering':'unknown','lights.ceiling':'unknown',
  'monitors.working':'project','monitors.soldering':'printing','outside.time':'night','outside.weather':'clear',
  'printers.a1':'idle','printers.h2c':'idle','panda.presence':'present','riley.presence':'present',
  'heating.demand':'off','heating.temperature':'unknown','christmas.mode':'on','wardrobe.door':'closed',
  'scalextric.mode':'off','cheerlights.color':'#008000'};
const observed=Date.now();
const fixtureSnapshot={schema:1,records:Object.entries(fixtureValues).map(([channel,value])=>
  ({schema:1,channel,value,source:roomSource(channel),observed_at:new Date(observed).toISOString(),expires_at:observed+90000}))};
const issuer='https://local-fixture.cloudflareaccess.com',audience='a'.repeat(64);
const {privateKey,publicKey}=await generateKeyPair('RS256');
const jwt=await new SignJWT({type:'app',email:'owner@example.com'}).setProtectedHeader({alg:'RS256'}).setSubject('local-fixture').setIssuer(issuer).setAudience(audience).setIssuedAt().setExpirationTime('5m').sign(privateKey);
const types={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'application/javascript','.txt':'text/plain','.gz':'application/gzip'};
const env={ACCESS_ISSUER:issuer,ACCESS_AUD:audience,ACCESS_EMAILS:JSON.stringify(['owner@example.com','andy@example.com','alex@example.com','dionne@example.com','said@example.com','sixth@example.com','seventh@example.com']),ASSETS:{fetch:async request=>{
  const name=basename(new URL(request.url).pathname),extension=name.slice(name.lastIndexOf('.'));
  try{return new Response(await readFile(join(assets,name)),{headers:{'Content-Type':types[extension]??'application/octet-stream'}});}catch{return new Response('Not found',{status:404});}
}}};
const handler=makeHandler({keys:()=>publicKey,feed:async()=>({schema:1,color:'#00ff00',status:'fresh',observedAt:new Date().toISOString(),sourceUpdatedAt:new Date().toISOString()})});
const server=createServer(async(incoming,outgoing)=>{
  try{
    const response=await handler(new Request('https://ambient.dynamicdevices.co.uk'+incoming.url,{method:incoming.method,headers:incoming.headers}),env);
    outgoing.writeHead(response.status,Object.fromEntries(response.headers));outgoing.end(Buffer.from(await response.arrayBuffer()));
  }catch{outgoing.writeHead(500);outgoing.end('Fixture failed');}
});
let child;
try{
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const base='http://127.0.0.1:'+server.address().port;
  if((await fetch(base,{signal:AbortSignal.timeout(3000)})).status!==401)throw new Error('Fixture must deny unauthenticated startup request');
  const url=base+'/explore/?christmas=on&wardrobe=closed';
  child=spawn(process.execPath,['scripts/check-room-preview.mjs'],{env:{...process.env,AMBIENT_FIXTURE_URL:url,AMBIENT_FIXTURE_ASSERTION:jwt,
    ...(wholeRoom?{AMBIENT_FIXTURE_ROOM_STATE:JSON.stringify(fixtureSnapshot)}:{})},stdio:['ignore','pipe','pipe']});
  let diagnostics='';child.stdout.on('data',data=>{diagnostics=(diagnostics+data).slice(-2000);});child.stderr.on('data',data=>{diagnostics=(diagnostics+data).slice(-2000);});
  const timer=setTimeout(()=>child.kill('SIGTERM'),40000);
  try{const [code]=await once(child,'exit');if(code!==0)throw new Error('Packaged preview browser check failed: '+diagnostics);}finally{clearTimeout(timer);}
  console.log(JSON.stringify({ok:true,packagedAssets:assets,realAccessTokenUsed:false,unauthenticatedDenied:true,signedFixtureRendered:true,
    braveControlsAndIndependentScrolling:true,syntheticRoomSocket:wholeRoom,actualHomeFeedQualified:false}));
}finally{
  child?.kill('SIGTERM');server.closeAllConnections();await new Promise(resolve=>server.close(resolve));
}
