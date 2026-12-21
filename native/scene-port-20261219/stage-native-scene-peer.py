"""Stage/start only the named new finite peer; no sender or broker changes.
Assisted-by: Briar. h/t Hans Scharler — CheerLights Live. GPL-3.0-or-later.
"""
import datetime
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import socket,os,pwd
if sys.flags.optimize:
 raise RuntimeError('Python optimisation is forbidden for authority checks')

home=Path(pwd.getpwuid(os.getuid()).pw_dir)
selection=json.loads((home/'.config/ambient-room/runtime.json').read_bytes())
PROPOSAL=Path(selection['development_proposal']);DIGEST=selection['development_digest']
proposal_root=home/'.cursor/config/action-proposals'
assert PROPOSAL.is_absolute() and '..' not in PROPOSAL.parts
assert PROPOSAL.parent==proposal_root and not PROPOSAL.is_symlink()
assert PROPOSAL.resolve(strict=True).parent==proposal_root.resolve(strict=True)
original=PROPOSAL.read_bytes()
verifier_env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON') and k not in ('NODE_OPTIONS','NODE_PATH')}
proof=subprocess.run([str(home/'.agents/skills/ops-security/scripts/action-approval-gui'),'--verify',str(PROPOSAL)],capture_output=True,timeout=20,env=verifier_env)
assert proof.returncode==0 and ('VERIFIED_PROPOSAL_SHA256='+DIGEST).encode() in proof.stdout
assert PROPOSAL.read_bytes()==original
g=json.loads(original);assert g['authority']['subject']==selection['execution_subject']
assert g['resources']['live_trial_workflow']['actor']=={'host':socket.gethostname(),'user':pwd.getpwuid(os.getuid()).pw_name,'uid':os.getuid(),'subject':selection['execution_subject']}
assert datetime.datetime.now(datetime.timezone.utc).timestamp()+920<datetime.datetime.fromisoformat(g['authority']['expires_at'].replace('Z','+00:00')).timestamp()
def bound_hashes(x):
 if isinstance(x,dict):
  if 'path' in x and 'sha256' in x:assert hashlib.sha256(Path(x['path']).read_bytes()).hexdigest()==x['sha256']
  for v in x.values():bound_hashes(v)
 elif isinstance(x,list):
  for v in x:bound_hashes(v)
bound_hashes(g)
target=g['resources']['proxmox']
SSH_NO_MULTIPLEX=['-o','ControlMaster=no','-o','ControlPath=none']
route=dict(line.split(' ',1) for line in subprocess.check_output(['ssh',*SSH_NO_MULTIPLEX,'-G',target['alias']],text=True,stderr=subprocess.DEVNULL).splitlines() if ' ' in line)
assert route['hostname']==target['address'] and route['user']==target['user']
port=int(route['port']);assert 1<=port<=65535 and port==int(target.get('port',22))
known_host=target['address'] if port==22 else '['+target['address']+']:'+str(port)
known=subprocess.check_output(['ssh-keygen','-F',known_host],timeout=5)
ed=b'\n'.join(line for line in known.splitlines() if not line.startswith(b'#') and len(line.split())>=3 and line.split()[1]==b'ssh-ed25519')+b'\n'
assert target['ed25519'].encode() in subprocess.check_output(['ssh-keygen','-lf','-','-E','sha256'],input=ed,timeout=5)
GUEST=r'''
import base64,datetime,fcntl,hashlib,json,math,os,pathlib,pwd,re,stat,subprocess,sys,tempfile,time
if sys.flags.optimize:
 raise RuntimeError('Python optimisation is forbidden for source staging')
def source_runtime(cutoff,now,previous=890):
 runtime=min(previous,math.floor(cutoff-now-12))
 assert 0<runtime<=590
 return runtime
def validate_startup(unit,stage,runtime):
 end=time.monotonic()+2
 while True:
  actual=dict(line.split('=',1) for line in subprocess.check_output(['systemctl','show',unit+'.service','-pActiveState','-pSubState','-pMainPID','-pInvocationID','-pRuntimeMaxUSec','-pTimeoutStopUSec','-pMemoryMax','-pMemorySwapMax','-pTasksMax','-pCPUQuotaPerSecUSec','-pNoNewPrivileges','-pCapabilityBoundingSet','-pKillMode'],text=True,timeout=2).splitlines())
  assert actual['ActiveState'] in ['activating','active'],'owned peer did not enter startup'
  assert actual['MemoryMax']==str(512*1024*1024) and actual['MemorySwapMax']=='0' and actual['TasksMax']=='32' and actual['CPUQuotaPerSecUSec']=='1s','owned peer resource bounds changed'
  span=sum(float(n)*{'min':60,'s':1}[u] for n,u in re.findall(r'([0-9.]+)(min|s)',actual['RuntimeMaxUSec']))
  assert span==runtime and actual['TimeoutStopUSec']=='10s','owned peer whole deadline changed'
  assert actual['NoNewPrivileges']=='yes' and actual['CapabilityBoundingSet']=='' and actual['KillMode']=='control-group','owned peer security controls changed'
  if actual['ActiveState']=='active' and actual['SubState']=='running' and int(actual['MainPID'])>0:
   try:cmdline=pathlib.Path('/proc/'+actual['MainPID']+'/cmdline').read_bytes()
   except FileNotFoundError:cmdline=b''
   if cmdline.split(b'\0')==[b'/usr/bin/python3',b'-I',b'-S',b'-E',b'-B',str(stage/'browser-room-peer.py').encode(),b'']:
    return actual
  if time.monotonic()>=end:raise TimeoutError('owned peer executable not observed during bounded startup')
  time.sleep(.025)
request=json.load(sys.stdin);closure=request['closure'];assert closure['mode'] in ('ten-minute-qualification','native-ten-minute-10fps')
runtime=890
if 'production_cutoff_utc' in closure:
 cutoff=datetime.datetime.fromisoformat(closure['production_cutoff_utc'].replace('Z','+00:00')).timestamp()
 # Independent guest systemd deadline includes its10s stop and2s clock margin.
 runtime=source_runtime(cutoff,time.time(),runtime)
assert closure['proposal_sha256']==EXPECTED_DIGEST
unitraw=subprocess.check_output(['systemctl','cat','ambient-room.service'])
assert hashlib.sha256(unitraw).hexdigest()=='ffcc3a156d528853c47d0b57b7e5ce835da5c32996f653fb1c52b35c5952e24f'
state=dict(line.split('=',1) for line in subprocess.check_output(['systemctl','show','ambient-room.service','-pActiveState','-pMainPID','-pControlGroup'],text=True).splitlines())
assert state['MainPID']=='0' and state['ActiveState'] in ['failed','inactive']
if state['ControlGroup']:
 p=pathlib.Path('/sys/fs/cgroup')/state['ControlGroup'].lstrip('/')/'cgroup.procs';assert not p.exists() or not p.read_text().strip()
for proc in pathlib.Path('/proc').iterdir():
 if not proc.name.isdigit() or proc.name==str(os.getpid()):continue
 try:cmd=(proc/'cmdline').read_bytes()
 except (FileNotFoundError,ProcessLookupError):continue
 assert not (b'/opt/ambient-room/' in cmd or b'/var/lib/ambient-room/diagnostics/' in cmd),'Another ambient workload active'
mem=dict(line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines());assert int(mem['MemAvailable'].split()[0])*1024>=512*1024*1024
payload={}
assert set(request['files'])==set(closure['files'])
for name,value in request['files'].items():
 assert re.fullmatch(r'[A-Za-z0-9._-]+',name) and name not in ['.','..','closure.json','launch.lock','.cancelled']
 raw=base64.b64decode(value,validate=True);assert hashlib.sha256(raw).hexdigest()==closure['files'][name];payload[name]=raw
assert hashlib.sha256(payload['accepted.m4a']).hexdigest()=='d914dff4eab0b5999af96974152581fbf35e524175a3f43630939cff02a93bef'
base=pathlib.Path('/var/lib/ambient-room/diagnostics');v=os.statvfs(base)
video_reserve=0 if closure.get('role')=='original-source-only' else 2*450000000
assert v.f_bavail*v.f_frsize>sum(map(len,payload.values()))+video_reserve+8*1024*1024
if request.get('registration'):
 registration=request['registration'];stage=pathlib.Path(registration['stage'])
 assert stage.parent==base and re.fullmatch(r'browser-ten-minute-20261218-[a-z0-9_]+',stage.name)
 assert registration['unit']=='ambient-'+stage.name+'.service'
 stage.mkdir(mode=0o711) # exclusive; never reuse an old stage/unit
else:stage=pathlib.Path(tempfile.mkdtemp(prefix='browser-ten-minute-20261218-',dir=base))
os.chmod(stage,0o711)
user=pwd.getpwnam('ambient');assert user.pw_uid!=0
results=stage/'results';results.mkdir(mode=0o700);os.chown(results,user.pw_uid,user.pw_gid)
for name,raw in payload.items():
 fd=os.open(stage/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644)
 with os.fdopen(fd,'wb') as output:output.write(raw);output.flush();os.fsync(output.fileno())
fd=os.open(stage/'closure.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644)
with os.fdopen(fd,'w') as output:json.dump(closure,output);output.flush();os.fsync(output.fileno())
for name in ['in.fifo','out.fifo']:os.mkfifo(stage/name,0o600);os.chown(stage/name,user.pw_uid,user.pw_gid)
unit='ambient-'+stage.name
args=['systemd-run','--unit='+unit,'--collect','--property=User=ambient','--property=Group=ambient','--property=CPUQuota=100%','--property=MemoryMax=512M','--property=MemorySwapMax=0','--property=TasksMax=32','--property=RuntimeMaxSec='+str(runtime),'--property=TimeoutStopSec=10','--property=KillMode=control-group','--property=NoNewPrivileges=yes','--property=CapabilityBoundingSet=','--property=UMask=0077','--property=LoadCredentialEncrypted=mqtt-password:/etc/ambient-room/mqtt-password.cred','--setenv=PYTHONDONTWRITEBYTECODE=1','/usr/bin/python3','-I','-S','-E','-B',str(stage/'browser-room-peer.py')]
code=1;actual={};failure=None
# Share launch/cancel ordering with exact-owned cleanup. Once cancelled this
# reserved stage can never launch, even if an SSH request arrives late.
launch_lock=os.open(stage/'launch.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
fcntl.flock(launch_lock,fcntl.LOCK_EX)
assert not (stage/'.cancelled').exists(), 'Reserved source launch cancelled'
try:
 if 'production_cutoff_utc' in closure:
  # Filesystem staging must consume, never reset, the absolute allowance.
  runtime=source_runtime(cutoff,time.time(),runtime)
  args=[('--property=RuntimeMaxSec='+str(runtime)) if a.startswith('--property=RuntimeMaxSec=') else a for a in args]
 run=subprocess.run(args,capture_output=True,timeout=15)
 if run.stderr:sys.stderr.buffer.write(run.stderr)
 if run.returncode==0:actual=validate_startup(unit,stage,runtime);code=0
 else:failure='systemd-run exit '+str(run.returncode)
except Exception as error:
 failure=type(error).__name__+': '+str(error)
finally:
 if code!=0:
  try:
   owned=dict(line.split('=',1) for line in subprocess.check_output(['systemctl','show',unit+'.service','-pActiveState','-pExecStart','-pInvocationID'],text=True,timeout=2).splitlines())
   if owned['ActiveState'] in ['activating','active','deactivating']:
    assert ('argv[]=/usr/bin/python3 -I -S -E -B '+str(stage/'browser-room-peer.py')+' ;') in owned['ExecStart']
    subprocess.run(['systemctl','stop',unit+'.service'],check=True,timeout=12)
   cleanup=dict(line.split('=',1) for line in subprocess.check_output(['systemctl','show',unit+'.service','-pActiveState','-pMainPID','-pControlGroup'],text=True,timeout=2).splitlines())
   assert cleanup['ActiveState'] in ['inactive','failed'] and cleanup['MainPID']=='0'
   cgroup=cleanup['ControlGroup'];procs=pathlib.Path('/sys/fs/cgroup')/cgroup.lstrip('/')/'cgroup.procs'
   assert not cgroup or not procs.exists() or not procs.read_text().strip()
  except Exception as cleanup_error:failure=(failure or 'launch failed')+'; owned cleanup '+type(cleanup_error).__name__
 # Even failed/ambiguous startup returns the exact owned identity, so the
 # caller can reconcile/stop it rather than orphaning a finite guest unit.
 print(json.dumps({'stage':str(stage),'unit':unit+'.service','launch_exit_code':code,'startup':actual,'startup_error':failure}),flush=True)
raise SystemExit(code)
'''
HOST=r'''
import json,socket,subprocess,sys
if sys.flags.optimize:
 raise RuntimeError('Python optimisation is forbidden for host checks')
request=json.load(sys.stdin);target=request['target'];assert socket.gethostname()==target['node']
ct=str(target['ct']);assert ct.isdecimal()
config=dict(line.split(': ',1) for line in subprocess.check_output(['pct','config',ct],text=True).splitlines() if ': ' in line)
assert all(config.get(k)==v for k,v in {'unprivileged':'1','cores':'2','memory':'768','swap':'0'}.items())
run=subprocess.run(['pct','exec',ct,'--','python3','-I','-S','-E','-B','-c',request['code']],input=json.dumps(request['package']).encode(),capture_output=True,timeout=40)
assert len(run.stdout)<=(16384 if request.get('dependencies_only') else 4096);sys.stdout.buffer.write(run.stdout);sys.stderr.buffer.write(run.stderr);raise SystemExit(run.returncode)
'''
if sys.argv[1]=='--source-dependencies':
 # Read only existing installed package identities on the admitted CT105. No
 # import of Paho, broker connection, staging, credentials or unit operation.
 code=(Path(__file__).parent/'source-paho-loader.py').read_text()+'\nprint(json.dumps(snapshot_paho()))\n'
 args=['ssh',*SSH_NO_MULTIPLEX,'-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ForwardAgent=no','-o','HostKeyAlias='+target['address'],target['alias'],'python3 -I -S -E -B -c '+shlex.quote(HOST)]
 run=subprocess.run(args,input=json.dumps({'target':target,'code':code,'package':None,'dependencies_only':True}).encode(),capture_output=True,timeout=50)
 assert run.returncode==0 and len(run.stdout)<=16384
 sys.stdout.buffer.write(run.stdout);raise SystemExit(0)
package=json.loads(Path(sys.argv[1]).read_bytes())
if len(sys.argv)>3:
 # Reverify the EXACT production approval locally, without running a sender,
 # consuming its attempt receipt or reading its stream key. The verifier also
 # binds the original stage-request hash; only a stricter cutoff is added here.
 config_path=str(Path(sys.argv[3]).absolute());node=sys.argv[4]
 def admitted_node(x):
  if isinstance(x,dict):
   if x.get('path')==node and x.get('sha256')==hashlib.sha256(Path(node).read_bytes()).hexdigest():return True
   return any(admitted_node(v) for v in x.values())
  return isinstance(x,list) and any(admitted_node(v) for v in x)
 assert admitted_node(g)
 verifier=(Path(__file__).parent/'live-production-authority.mjs').as_uri()
 code="import {verifyLiveProduction} from "+json.dumps(verifier)+";const x=await verifyLiveProduction(process.argv[1]);console.log(JSON.stringify({cutoff:x.trial.cutoff_utc,stage:x.trial.source_stage_request}));"
 checked=json.loads(subprocess.check_output([node,'--input-type=module','-e',code,config_path],timeout=30,env=verifier_env))
 assert checked['stage']=={'path':str(Path(sys.argv[1]).absolute()),'sha256':hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()}
 package['closure']['production_cutoff_utc']=checked['cutoff']
if len(sys.argv)>2:
 stage=sys.argv[2];registration={'stage':stage,'unit':'ambient-'+stage.rsplit('/',1)[-1]+'.service'}
 assert 'registration' not in package or package['registration']==registration
 package['registration']=registration
args=['ssh',*SSH_NO_MULTIPLEX,'-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ForwardAgent=no','-o','HostKeyAlias='+target['address'],target['alias'],'python3 -I -S -E -B -c '+shlex.quote(HOST)]
run=subprocess.run(args,input=json.dumps({'target':target,'code':'EXPECTED_DIGEST='+repr(DIGEST)+'\n'+GUEST,'package':package}).encode(),capture_output=True,timeout=50)
assert len(run.stdout)<=4096
if run.stdout:print(run.stdout.decode(),end='')
if run.stderr:sys.stderr.buffer.write(run.stderr)
if run.returncode:raise SystemExit('Finite peer staging/launch failed; reconcile stage/unit, no automatic retry')
