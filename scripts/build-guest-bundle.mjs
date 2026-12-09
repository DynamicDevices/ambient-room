// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// Resolve Ubuntu 24.04 dependencies without installing into the workstation.
import { mkdtemp, mkdir, writeFile, readFile, readdir, stat } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { spawn, execFileSync } from 'node:child_process';
import { once } from 'node:events';
import { resolve, join } from 'node:path';
import { tmpdir } from 'node:os';
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const directory=resolve('artifacts/guest-bundle');
await mkdir(directory,{recursive:true,mode:0o700});
const state=await mkdtemp(join(tmpdir(),'ambient-apt-'));
for(const name of ['empty','lists/partial','archives/partial','logs'])await mkdir(join(state,name),{recursive:true});
const status=execFileSync('ssh',['-o','BatchMode=yes','-o','ConnectTimeout=8','proxmox-host',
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
await apt(['upgrade','--download-only','--no-install-recommends','-y']);
await apt(['install','--download-only','--no-install-recommends','-y','ffmpeg','python3-av','nftables','ca-certificates']);
const packages=[];
for(const file of (await readdir(directory)).filter(name=>name.endsWith('.deb')).sort()){
  const path=join(directory,file),bytes=await readFile(path);
  const fields=execFileSync('dpkg-deb',['--show','--showformat=${Package}\t${Version}\t${Architecture}',path],{encoding:'utf8'}).split('\t');
  packages.push({file,name:fields[0],version:fields[1],architecture:fields[2],bytes:(await stat(path)).size,sha256:digest(bytes)});
}
const profile={schema:1,purpose:'ambient-room-static-360-rtmps-v1',sourceImage:'ubuntu-24.04-standard_24.04-2_amd64.tar.zst',sourceImageSha256:'75a827c4ea4b2bef42e0521f51ed869e398f56b0e6b131c3cd5d284a2e0e08b5',sourceDpkgStatusSha256:digest(status),sources,authenticatedAptMetadata:true,hostInstallation:false,packages};
const manifest=join(directory,'profile.json');await writeFile(manifest,JSON.stringify(profile,null,2)+'\n');
console.log(JSON.stringify({manifest,sha256:digest(await readFile(manifest)),packages:packages.length,bytes:packages.reduce((sum,p)=>sum+p.bytes,0),installPerformed:false}));
