// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// Resolve Ubuntu 24.04 dependencies without installing into the workstation.
import { mkdtemp, mkdir, writeFile, readFile, readdir, stat, copyFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { spawn, execFileSync } from 'node:child_process';
import { once } from 'node:events';
import { resolve, join } from 'node:path';
import { tmpdir } from 'node:os';
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const brokerMode=process.env.AMBIENT_BROKER_CT!==undefined;
const existingCt=process.env.AMBIENT_BROKER_CT??process.env.AMBIENT_MQTT_CT;
if(existingCt!==undefined && !/^[1-9][0-9]{2,5}$/.test(existingCt))throw new Error('Invalid existing guest ID');
const directory=resolve(brokerMode?'artifacts/broker-guest-bundle':existingCt?'artifacts/mqtt-guest-bundle':'artifacts/guest-bundle');
await mkdir(directory,{recursive:!existingCt,mode:0o700});
const state=await mkdtemp(join(tmpdir(),'ambient-apt-'));
for(const name of ['empty','lists/partial','archives/partial','logs'])await mkdir(join(state,name),{recursive:true});
const status=execFileSync('ssh',['-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
  '-o','HostKeyAlgorithms=ssh-ed25519','-o','ControlMaster=auto','-o','ControlPersist=600',
  '-o','ConnectTimeout=8','proxmox-host',existingCt?`pct exec ${existingCt} -- cat /var/lib/dpkg/status`:
  'tar --zstd -xOf /var/lib/vz/template/cache/ubuntu-24.04-standard_24.04-2_amd64.tar.zst ./var/lib/dpkg/status'],{maxBuffer:8*1024*1024});
await writeFile(join(state,'status'),status,{mode:0o600});
const sources='deb [arch=amd64 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu noble main universe\n'+
  'deb [arch=amd64 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu noble-updates main universe\n'+
  'deb [arch=amd64 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://security.ubuntu.com/ubuntu noble-security main universe\n';
await writeFile(join(state,'sources.list'),sources);
await writeFile(join(state,'empty.conf'),'');
const config=`Dir::Etc::parts "${state}/empty";
Dir::Etc::main "${state}/empty.conf";
Dir::Etc::sourcelist "${state}/sources.list";
Dir::Etc::sourceparts "${state}/empty";
Dir::State::status "${state}/status";
Dir::State::extended_states "${state}/extended_states";
Dir::State::lists "${state}/lists";
Dir::Etc::preferences "${state}/empty.conf";
Dir::Etc::preferencesparts "${state}/empty";
Dir::Etc::netrc "${state}/empty.conf";
Dir::Etc::netrcparts "${state}/empty";
Dir::Log "${state}/logs";
Dir::Cache::archives "${directory}/";
Dir::Cache::pkgcache "${state}/pkgcache.bin";
Dir::Cache::srcpkgcache "${state}/srcpkgcache.bin";
APT::Architecture "amd64";
APT::Install-Recommends "false";
APT::Install-Suggests "false";
APT::Get::Assume-Yes "true";
Acquire::ForceIPv4 "true";
Acquire::https::Timeout "20";
Acquire::Retries "0";
Acquire::Languages "none";
`;
const configuration=join(state,'apt.conf');await writeFile(configuration,config);
await mkdir(join(directory,'partial'),{recursive:true});
const env={...process.env,APT_CONFIG:configuration};
let brokerReceipt=null,brokerFiles=[];
if(brokerMode){
  if(existingCt!=='105')throw new Error('Broker preparation is only for the approved CT105');
  const receiptPath=process.env.AMBIENT_BROKER_RECEIPT;
  if(!receiptPath)throw new Error('Authenticated package receipt required');
  brokerReceipt=JSON.parse(await readFile(receiptPath,'utf8'));
  if(brokerReceipt.publisher_fingerprint!=='7B2FBD7C964368452615DB74E633D0D8216D1222'||brokerReceipt.authentication?.verifier!=='APT native gpgv method'||brokerReceipt.packages?.length!==2)throw new Error('Unexpected package authentication receipt');
  for(const item of brokerReceipt.packages){
    if(!['mosquitto','libmosquitto1'].includes(item.name)||item.version!=='2.1.4-0mosquitto1~noble1'||digest(await readFile(item.file))!==item.sha256)throw new Error('Authenticated local package drift');
    if(item.name==='mosquitto'&&item.sha256!=='bcc4b7d747885dfaa20cf376b1b61df1943f803f17f839b40cba6c0aaa750da1')throw new Error('Approved broker digest mismatch');
    brokerFiles.push(resolve(item.file));
  }
}
async function apt(args){
  const child=spawn('apt-get',args,{env,stdio:['ignore','pipe','pipe']});
  let tail='';for(const stream of [child.stdout,child.stderr])stream.on('data',data=>{tail=(tail+data).slice(-1800);});
  const timer=setTimeout(()=>child.kill('SIGTERM'),180000);
  let code,signal;try{[code,signal]=await once(child,'exit');}finally{clearTimeout(timer);}
  if(code!==0)throw new Error(`APT ${args[0]} failed (${code??signal}): ${tail}`);
  console.log(`APT ${args[0]} completed`);
}
console.log(`Isolated Ubuntu dependency resolution: ${state}; no host installation`);
await apt(['update','-qq']);
// Stage current supported base updates too; the 2024 archive is not a claim
// that its original packages are still secure in December 2026.
if(!existingCt)await apt(['upgrade','--download-only','--no-install-recommends','-y']);
await apt(['install','--download-only','--no-install-recommends','-y',
  ...(brokerMode?brokerFiles:existingCt?['python3-paho-mqtt']:['ffmpeg','python3-av','nftables','ca-certificates'])]);
if(brokerMode)for(const item of brokerReceipt.packages)await copyFile(item.file,join(directory,item.file.split('/').at(-1)));
const packages=[];
for(const file of (await readdir(directory)).filter(name=>name.endsWith('.deb')).sort()){
  const path=join(directory,file),bytes=await readFile(path);
  const fields=execFileSync('dpkg-deb',['--show','--showformat=${Package}\t${Version}\t${Architecture}',path],{encoding:'utf8'}).split('\t');
  packages.push({file,name:fields[0],version:fields[1],architecture:fields[2],bytes:(await stat(path)).size,sha256:digest(bytes)});
}
const base=brokerMode?{purpose:'ambient-room-restricted-broker-v1',existingGuestCt:Number(existingCt),upstreamPublisher:brokerReceipt.publisher_fingerprint,upstreamInReleaseSha256:brokerReceipt.inrelease_sha256}:existingCt?{purpose:'ambient-room-mqtt-subscriber-v1',existingGuestCt:Number(existingCt)}:
  {purpose:'ambient-room-static-360-rtmps-v1',sourceImage:'ubuntu-24.04-standard_24.04-2_amd64.tar.zst',sourceImageSha256:'75a827c4ea4b2bef42e0521f51ed869e398f56b0e6b131c3cd5d284a2e0e08b5'};
const profile={schema:1,...base,sourceDpkgStatusSha256:digest(status),sources,authenticatedAptMetadata:true,hostInstallation:false,packages};
const manifest=join(directory,'profile.json');await writeFile(manifest,JSON.stringify(profile,null,2)+'\n');
console.log(JSON.stringify({manifest,sha256:digest(await readFile(manifest)),packages:packages.length,bytes:packages.reduce((sum,p)=>sum+p.bytes,0),installPerformed:false}));
