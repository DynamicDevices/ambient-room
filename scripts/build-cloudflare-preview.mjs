// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Settings are private deployment metadata, never checked into this public repo.
import {readFile,writeFile,mkdir,mkdtemp,copyFile,readdir} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {build} from 'esbuild';
import {accessSettings} from '../cloudflare/worker.mjs';
import {digitaltwinsSettings} from './digitaltwins-settings.mjs';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const flags=process.argv.slice(3);
if(!process.argv[2]||flags.some(flag=>!['--room','--digitaltwins'].includes(flag))||new Set(flags).size!==flags.length)throw new Error('Provide private settings JSON path and optional --room / --digitaltwins');
const roomLive=flags.includes('--room'),digitaltwins=flags.includes('--digitaltwins');
const settings=JSON.parse(await readFile(process.argv[2],'utf8'));
const twinsConfig=digitaltwins?digitaltwinsSettings(settings):null;
if(!digitaltwins)accessSettings(settings);
await mkdir(join(root,'artifacts'),{recursive:true});
const stage=await mkdtemp(join(root,'artifacts/cloudflare-preview-'));
const assets=join(stage,'assets');await mkdir(assets,{mode:0o700});
await build({entryPoints:[join(root,'public/room3d.js')],bundle:true,format:'esm',legalComments:'linked',outfile:join(assets,'room3d.bundle.js')});
let html=(await readFile(join(root,'public/room3d.html'),'utf8'))
  .replace('<head>',`<head><meta name="ambient-live" content="${roomLive?'room':'tall'}">`)
  .replace('The room is yours. The light is a preview.',roomLive?'Read-only room observations. Missing sources remain unknown.':'The tall lamp follows Home Assistant. Everything else is a local preview.')
  .replace('SIMULATED · HOME ASSISTANT NOT CONNECTED',roomLive?'LIVE OBSERVATION · READ ONLY':'TALL LAMP LIVE · OTHER CONTROLS SIMULATED')
  .replace('Nothing in your home is being controlled or observed.',roomLive?'Reported room state is observed read-only. Modes follow manual HA helpers. Nothing in your home is controlled.':'The tall lamp’s reported state is observed read-only. Nothing in your home is controlled.')
  .replace('LOCAL ONLY · NO BROADCAST','PRIVATE PREVIEW · NO HOME CONTROL')
  .replace('href="/">← 2D stream',digitaltwins?'href="/">← Digital Sandbox':'href="/explore/">Room preview')
  .replace('Third-party notices</a>','Third-party notices</a> · <a href="/source.tar.gz">Source (GPLv3+)</a>');
if(digitaltwins)html=html
  .replace(/<meta name="ambient-live" content="[^"]*">/,'<meta name="ambient-live" content="demo">')
  .replace(/LIVE OBSERVATION · READ ONLY|TALL LAMP LIVE · OTHER CONTROLS SIMULATED/g,'DEMO HOUSEHOLD STATE · NOT LIVE HOME DATA')
  .replace('PRIVATE PREVIEW · NO HOME CONTROL','PUBLIC ROOM · DEMO HOUSEHOLD STATE')
  .replace(/Read-only room observations\. Missing sources remain unknown\.|The tall lamp follows Home Assistant\. Everything else is a local preview\./g,'Demo household state. These controls do not observe or control the physical home.')
  .replace(/Reported room state is observed read-only\. Modes follow manual HA helpers\. Nothing in your home is controlled\.|The tall lamp’s reported state is observed read-only\. Nothing in your home is controlled\./g,'Demo household state only. The real household feed remains protected.')
  .replace('</footer>','<div data-briar-room-session><a class="briar-account" href="/auth/login?returnTo=%2Frooms%2Falex%2F">Sign in</a></div></footer>');
await writeFile(join(assets,'room3d.html'),html,{mode:0o600});
const musicModules=['room-christmas-pcm-worker.js','room-christmas-pcm.js','room-christmas-score.js','room-score.js',
  'room-everyday-pcm-worker.js','room-everyday-pcm.js','after-the-workbench.wav'];
for(const file of ['room3d.css',...musicModules])await copyFile(join(root,'public',file),join(assets,file));
if(digitaltwins)for(const file of ['sandbox.html','sandbox.css'])await copyFile(join(root,'public',file),join(assets,file));
for(const file of ['LICENSE','ATTRIBUTION.md'])await copyFile(join(root,file),join(assets,file));
await writeFile(join(assets,'THIRD_PARTY_NOTICES.txt'),await readFile(join(root,'public/THIRD_PARTY_NOTICES.txt'),'utf8')+'\n\nWorker JWT verification: jose 6.3.1\n\n'+await readFile(join(root,'node_modules/jose/LICENSE.md'),'utf8'),{mode:0o600});
// Corresponding source includes both entrypoints in every build.
{
  const notices=[];
  for(const name of ['@auth0/auth0-server-js','@auth0/auth0-auth-js','openid-client','oauth4webapi']){
    const dir=join(root,'node_modules',name);
    const pkg=JSON.parse(await readFile(join(dir,'package.json'),'utf8'));
    const license=(await readdir(dir)).find(name=>/^license(?:\.(?:md|txt))?$/i.test(name));
    if(!license)throw new Error('Missing SDK dependency licence: '+name);
    notices.push(name+' '+pkg.version+'\n'+await readFile(join(dir,license),'utf8'));
  }
  const file=join(assets,'THIRD_PARTY_NOTICES.txt');
  await writeFile(file,await readFile(file,'utf8')+'\n\n'+notices.join('\n\n'),{mode:0o600});
}
// Exact corresponding source, not a repository archive: no photos, artifacts,
// private deployment settings, credentials or email allowlist can enter it.
const source=join(stage,'source');await mkdir(source,{mode:0o700});
const sourceNames=['LICENSE','ATTRIBUTION.md','AGENTS.md','package.json','package-lock.json','cheerlights.mjs','cloudflare/worker.mjs','cloudflare/lamp-live.mjs','scripts/build-cloudflare-preview.mjs','scripts/digitaltwins-settings.mjs','public/room3d.html','public/room3d.css','public/THIRD_PARTY_NOTICES.txt','public/after-the-workbench.wav',
  ...(await readdir(join(root,'public'))).filter(name=>/^room[\w-]*\.js$/.test(name)&&!name.endsWith('.bundle.js')).map(name=>'public/'+name)];
sourceNames.push('cloudflare/digitaltwins-worker.mjs','cloudflare/digitaltwins-auth.mjs','cloudflare/sandbox-public.mjs','cloudflare/site-logout.mjs','cloudflare/site-session-ui.mjs');
sourceNames.push('cloudflare/room-visibility.mjs','cloudflare/public-room-ui.mjs');
sourceNames.push('public/sandbox.html','public/sandbox.css');
if(digitaltwins)sourceNames.push('docs/DIGITALTWINS-MIGRATION.md');
for(const name of sourceNames){await mkdir(dirname(join(source,name)),{recursive:true});await copyFile(join(root,name),join(source,name));}
await copyFile(join(assets,'THIRD_PARTY_NOTICES.txt'),join(source,'THIRD_PARTY_NOTICES.txt'));
const deploymentHelp=digitaltwins
  ? 'Digital twins Auth0 candidate. See docs/DIGITALTWINS-MIGRATION.md. Required settings: AUTH0_DOMAIN=briar.uk.auth0.com, AUTH0_CLIENT_ID, DIGITALTWINS_ACCESS (JSON object or string), DIGITALTWINS_LIFETIME=ongoing (no cutoff) or DIGITALTWINS_STOP_AT (approved future UTC timestamp). Inject AUTH0_CLIENT_SECRET, AUTH0_SESSION_SECRET (64 lowercase hex characters) BRIAR_LOGOUT_SECRET (64 lowercase hex characters) and LAMP_PUBLISH_KEY separately as Worker secrets. Callback: https://sandbox.briar.codes/auth/callback. Logout return: https://briar.codes/?signedout=1. Private settings are not included.'
  : 'Cloudflare deployment requires private ACCESS_ISSUER, ACCESS_AUD and ACCESS_EMAILS settings; none are included.';
await writeFile(join(source,'BUILD.txt'),'Ambient Room private preview. Assisted-by: Briar.\nGPL-3.0-or-later; h/t Hans Scharler — https://cheerlights.com/live/\nRun npm ci, then npm run build to rebuild the browser bundle.\n'+deploymentHelp+'\n',{mode:0o600});
execFileSync('tar',['-czf',join(assets,'source.tar.gz'),'-C',source,'.'],{timeout:10000});
const config={name:'ambient-room-preview',account_id:'51e90cf10e3adee37feb278efd429c74',main:join(root,'cloudflare/worker.mjs'),
  compatibility_date:'2026-12-09',compatibility_flags:['nodejs_compat'],workers_dev:false,preview_urls:false,
  routes:[{pattern:'ambient.dynamicdevices.co.uk',custom_domain:true},{pattern:'ambient-feed.dynamicdevices.co.uk',custom_domain:true}],
  durable_objects:{bindings:[{name:'TALL_LAMP',class_name:'TallLamp'}]},
  migrations:[{tag:'tall-lamp-v1',new_sqlite_classes:['TallLamp']}],
  assets:{directory:assets,binding:'ASSETS',run_worker_first:true,html_handling:'none',not_found_handling:'none'},
  vars:{ACCESS_ISSUER:settings.ACCESS_ISSUER,ACCESS_AUD:settings.ACCESS_AUD,ACCESS_EMAILS:settings.ACCESS_EMAILS},
  observability:{enabled:false}};
if(digitaltwins){
  Object.assign(config,twinsConfig);
  // AUTH0_CLIENT_SECRET, AUTH0_SESSION_SECRET, BRIAR_LOGOUT_SECRET and LAMP_PUBLISH_KEY are injected
  // separately as Worker secrets. They never enter config, assets or source.
}
await writeFile(join(stage,'wrangler.json'),JSON.stringify(config,null,2)+'\n',{mode:0o600});
const names=['room3d.html','room3d.css','room3d.bundle.js','room3d.bundle.js.LEGAL.txt',...musicModules,'LICENSE','ATTRIBUTION.md','THIRD_PARTY_NOTICES.txt','source.tar.gz'];
if(digitaltwins)names.push('sandbox.html','sandbox.css');
const hashes={};for(const name of names)hashes[name]=createHash('sha256').update(await readFile(join(assets,name))).digest('hex');
hashes['worker.mjs']=createHash('sha256').update(await readFile(join(root,'cloudflare/worker.mjs'))).digest('hex');
hashes['lamp-live.mjs']=createHash('sha256').update(await readFile(join(root,'cloudflare/lamp-live.mjs'))).digest('hex');
if(digitaltwins)for(const name of ['digitaltwins-worker.mjs','digitaltwins-auth.mjs','sandbox-public.mjs','site-logout.mjs','site-session-ui.mjs','room-visibility.mjs','public-room-ui.mjs'])hashes[name]=createHash('sha256').update(await readFile(join(root,'cloudflare',name))).digest('hex');
await writeFile(join(stage,'manifest.json'),JSON.stringify({files:hashes,privatePhotosIncluded:false,source:root},null,2)+'\n',{mode:0o600});
console.log(JSON.stringify({config:join(stage,'wrangler.json'),manifest:join(stage,'manifest.json'),assetCount:names.length}));
