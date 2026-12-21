// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Freeze offline inputs for ONE later signed live trial. No source connection,
// renderer run, qualification, credential read, event operation or broadcaster.
import assert from 'node:assert/strict';
import {readFile,writeFile,mkdtemp,access} from 'node:fs/promises';
import {randomBytes} from 'node:crypto';
import {verify,sha,digest,guardedUnit} from './guarded-unit.mjs';
import {prepareLocalNative} from './prepare-local-native.mjs';
import {sourceOnlyPeer,sourceOnlyTransport,sourceClosure} from './source-only-peer.mjs';
import {proposalDirectory} from './runtime-selection.mjs';
import {rendererBuildBinding} from './renderer-build-binding.mjs';
import {resolve} from 'node:path';
import {requireContainedPath} from './contained-path.mjs';
import {requireRetainedProof} from './retained-proof.mjs';
import {runCommand} from './finite-io.mjs';
import {requireSignedNative10Profile} from './native10-live-profile.mjs';
export async function readRetainedProof(priorProofPath){
 const raw=await readFile(priorProofPath).catch(()=>{throw Error('Required priorProofPath is unavailable; supply a retained completed native packet proof, never launch a replacement test');});
 const prior=JSON.parse(raw);
 requireRetainedProof(prior);assert.equal(sha(await readFile(prior.native.tool)),prior.build.candidate_sha256,'Retained executable bytes changed');return prior;
}
export async function prepareNativeLiveTrial(productionProposal,{priorProofPath}={}){
 requireContainedPath(productionProposal,proposalDirectory,{future:true});
 await assert.rejects(access(productionProposal),e=>e.code==='ENOENT');
 const grant=await verify({minimumRemainingMs:920000}),root=grant.resources.private_evidence,work=grant.resources.source_worktree;
  const {mode,profile}=requireSignedNative10Profile(grant.resources.native10_live_preparation?.profile);
 assert(typeof priorProofPath==='string'&&resolve(priorProofPath)===priorProofPath&&priorProofPath.startsWith(root+'/')&&priorProofPath.endsWith('/result.json'),'Supply the retained priorProofPath as the second CLI argument');
 requireContainedPath(priorProofPath,root,{nested:true});
 await readRetainedProof(priorProofPath);
 const out=await mkdtemp(root+'/native-live-trial-'),save=(name,value)=>writeFile(out+'/'+name,JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
  const config=await prepareLocalNative({out,mode,synthetic:false,priorProofPath});
  assert.equal(config.mode,mode,'Prepared runtime must use the exact signed profile mapping');
 const files={};
 const paho=await runCommand('/usr/bin/python3',['-I','-S','-E','-B',import.meta.dirname+'/stage-native-scene-peer.py','--source-dependencies'],{timeout:60000,maxBuffer:16384});
 assert.equal(paho.status,0,'Existing CT105 Paho metadata required; never install a replacement');
 const pahoManifest=JSON.parse(paho.stdout);assert.equal(pahoManifest.schema,1);assert.equal(pahoManifest.root,'/usr/lib/python3/dist-packages/paho');
 files['paho-manifest.json']=paho.stdout;
 const pahoLoader=import.meta.dirname+'/source-paho-loader.py';files['source-paho-loader.py']=await readFile(pahoLoader);config.sources[pahoLoader]=sha(files['source-paho-loader.py']);
 for(const name of ['browser-room-peer.py','browser_room_transport.py','browser_qualification_media.py','room_state.py','room_mqtt.py','lamp_state.py','lamp_mqtt.py']){
  const path=work+'/scripts/guest/'+name,raw=await readFile(path);config.sources[path]=sha(raw);
  files[name]=name==='browser-room-peer.py'?Buffer.from(await sourceOnlyPeer(raw.toString(),grant.authority.subject)):name==='browser_room_transport.py'?Buffer.from(sourceOnlyTransport(raw.toString())):raw;
 }
 const generated=out+'/source-peer.py';await writeFile(generated,files['browser-room-peer.py'],{flag:'wx',mode:0o600});config.sources[generated]=sha(files['browser-room-peer.py']);
 const body=import.meta.dirname+'/native-source-peer-body.py';config.sources[body]=sha(await readFile(body));
 files['accepted.m4a']=await readFile(config.media_stage+'/accepted.m4a');
 // Audio is a packet-copy preparation step, not a paced qualification run.
 const deadline=Number(BigInt(config.local_deadline_us))/1000;
 await writeFile(out+'/worker-config.json',JSON.stringify(config,null,2)+'\n',{mode:0o600});
 await guardedUnit({out,name:'live-audio-prepare',tool:grant.resources.local_media_placement.installed_pyav.python.path,
  args:['-I','-S','-E','-B','-X','pycache_prefix=/proc/ambient-room-no-bytecode',import.meta.dirname+'/local-media-peer.py','--prepare',out+'/worker-config.json'],seconds:150,
  wholeDeadlineMonoMs:deadline,outputPath:out+'/audio-prepare.json'});
 const audio=JSON.parse(await readFile(config.media_stage+'/results/audio.json'));
 assert.equal(audio.accepted_audio_sha256,sha(files['accepted.m4a']));assert.equal(audio.cycle_sample_rate,48000);
 assert(audio.cycle_samples%1024===0&&Math.abs(audio.duration_seconds-audio.cycle_samples/48000)<.1);
 assert(audio.levels.length===12000&&audio.levels.every(row=>row.length===2&&row.every(v=>Number.isFinite(v)&&v>=0&&v<=1)));
 for(const name of ['audio-timeline.m4a','audio.json']){const path=config.media_stage+'/results/'+name;config.sources[path]=sha(await readFile(path));}
 const ca='/etc/ssl/certs/ca-certificates.crt';config.sources[ca]=sha(await readFile(ca));
 // Put the small stdlib-only bootstrap outside the mutable project checkout.
 // Read-only mode prevents accidental drift; it is not hostile-owner isolation.
 const launcher=out+'/pre-import-launcher.py',controller=import.meta.dirname+'/run-native-live-trial.mjs';
 await writeFile(launcher,await readFile(import.meta.dirname+'/pre-import-launcher.py'),{flag:'wx',mode:0o444});
 for(const path of [launcher,controller,process.execPath])config.sources[path]=sha(await readFile(path));
 config.live_launcher={path:launcher,sha256:config.sources[launcher],controller,node:process.execPath,receipt:out+'/pre-import-verified.json'};
 config.shutdown_budget=import.meta.dirname+'/live-shutdown-budget.json';
 const manifest={schema:1,mode:config.mode,grant:digest,backend:'native-egl-vaapi-live-original-receiver',sources:config.sources,build:rendererBuildBinding(config),
   guest_peer_sha256:sha(files['browser-room-peer.py']),audio_sha256:sha(files['accepted.m4a']),fps:profile.fps,frames:profile.long_mode_frames,width:profile.width,height:profile.height};
 config.renderer_binding_sha256=sha(JSON.stringify(manifest));
 const closure=sourceClosure({mode:config.mode,subject:grant.authority.subject,
  expires_at:grant.authority.expires_at,renderer_binding_sha256:config.renderer_binding_sha256,manifest,
  files});
 config.live_production={proposal:productionProposal};
 // Freeze inputs, never the DEV preparation clock. Each live consumer selects
 // verified production cutoff/expiry; native startup uses its actual unit origin.
 delete config.local_deadline_us;delete config.expires_at;
 await writeFile(out+'/worker-config.json',JSON.stringify(config,null,2)+'\n',{mode:0o600});
 const stage='/var/lib/ambient-room/diagnostics/browser-ten-minute-20261218-'+randomBytes(8).toString('hex');
 const registration={stage,unit:'ambient-'+stage.split('/').at(-1)+'.service'};
 await save('stage-request.private.json',{closure,registration,files:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,v.toString('base64')]))});
 await save('live-manifest.json',manifest);
 await save('prepared.json',{prepared:true,broadcast:false,output:out,configuration_sha256:sha(await readFile(out+'/worker-config.json')),
  source_stage_request_sha256:sha(await readFile(out+'/stage-request.private.json')),production_proposal:productionProposal,
  deadline_origin:'verified-production-cutoff-and-unit-entry',source_connection_started:false,credential_accessed:false});
 return {out,config};
}
if(process.argv[1]===import.meta.filename){const {out}=await prepareNativeLiveTrial(process.argv[2],{priorProofPath:process.argv[3]});console.log(JSON.stringify({prepared:true,output:out,broadcast:false,credential_accessed:false}));}
