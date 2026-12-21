# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Trusted-desktop production bootstrap; imports only installed stdlib.

The operator must check this launcher's signed digest with the existing external
authority verifier BEFORE starting it. It is not protection against a compromised
Framework/ajlennon account. No project module is imported before closure checks.
"""
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import signal
import subprocess
import sys
import time


def utc(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z',value):raise ValueError('absolute UTC required')
    import datetime
    return datetime.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()


def credit_from_page(page,event_id,channel_id,credit):
    # Parse data, never evaluate YouTube JavaScript or accept a page title as ID.
    for marker in ('var ytInitialPlayerResponse =','ytInitialPlayerResponse ='):
        at=page.find(marker)
        if at>=0:
            player,_=json.JSONDecoder().raw_decode(page[at+len(marker):].lstrip())
            details=player.get('videoDetails',{})
            if not isinstance(details,dict) or not details.get('videoId') or not details.get('channelId'):raise ValueError('public event metadata unavailable')
            if details.get('videoId')!=event_id or details.get('channelId')!=channel_id:raise ValueError('wrong public event')
            description=details.get('shortDescription','')
            if not isinstance(description,str) or credit not in description:raise ValueError('audience credit missing')
            return hashlib.sha256(description.encode()).hexdigest()
    raise ValueError('public event description unavailable')


def verify_public_credit(trial):
    import ssl
    import urllib.request
    event=trial['destination']['event_id'];channel=trial['destination']['channel_id']
    if not re.fullmatch('[a-zA-Z0-9_-]{11}',event):raise ValueError('exact YouTube event ID required')
    url='https://www.youtube.com/watch?v='+event
    expected={'url':url,'method':'GET','credentials':False,'maximum_bytes':4194304}
    if trial['public_credit_readback']!=expected:raise ValueError('separate exact public-read authority required')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*_):raise ValueError('public event redirect refused')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=trial['ca_file']['path'])))
    with opener.open(urllib.request.Request(url,headers={'User-Agent':'AmbientRoom-Credit-Preflight/1.0'}),timeout=10) as response:
        if response.status!=200 or response.geturl()!=url:raise ValueError('public event read failed')
        page=response.read(expected['maximum_bytes']+1)
    if len(page)>expected['maximum_bytes']:raise ValueError('public event page bound')
    return credit_from_page(page.decode('utf-8'),event,channel,trial['audience_credit'])


def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
    return h.hexdigest()


def verify_closure(sources):
    if not isinstance(sources,dict) or not sources:raise ValueError('source closure required')
    for path,digest in sources.items():
        if not isinstance(path,str) or not Path(path).is_absolute() or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('invalid source binding')
        if sha(path)!=digest:raise ValueError('source closure changed before imports')


def json_bytes(path):
    with open(path,'rb') as stream:raw=stream.read(1048577)
    if len(raw)>1048576:raise ValueError('evidence JSON bound')
    return raw


def read_json(path):
    return json.loads(json_bytes(path))


def read_bound_json(binding):
    raw=json_bytes(binding['path'])
    if hashlib.sha256(raw).hexdigest()!=binding['sha256']:raise ValueError('evidence binding changed')
    return json.loads(raw)


def require_verification_order(trial,config):
    if trial.get('verification_order')!='studio-before-ingest-public-before-go-live' or trial.get('go_live_requires_public_proof') is not True:raise ValueError('explicit Studio-first production approval required')
    root=config['output']
    if trial.get('post_ingest_verification')!={'intent':root+'/public-credit-intent.json','studio_observation':root+'/studio-ingest-observed.json','receipt':root+'/public-credit-result.json'}:raise ValueError('exact post-ingest evidence paths required')
    if trial.get('studio_preflight',{}).get('path')!=root+'/studio-preflight.json':raise ValueError('exact Studio evidence required')
    for key,name in [('state','studio-preflight-state.txt'),('screenshot','studio-preflight.png')]:
        if trial.get('studio_evidence',{}).get(key,{}).get('path')!=root+'/'+name:raise ValueError('exact Studio evidence required')


def verify_studio_preflight(trial,now=None):
    now=time.time() if now is None else now
    observed=read_bound_json(trial['studio_preflight']);setup=read_bound_json(trial['event_setup'])
    expected=trial['destination']
    if observed.get('schema')!=1 or observed.get('source')!='authenticated-studio-browser':raise ValueError('actual Studio evidence required')
    for key in ['event_id','channel_id','studio_url','visibility','auto_start','auto_stop']:
        if observed.get(key)!=expected[key] or setup.get(key)!=expected[key]:raise ValueError('Studio event or setting mismatch')
    if observed.get('auto_start') is not False or observed.get('auto_stop') is not True:raise ValueError('manual Go live and automatic stop required')
    if observed.get('visibility')!='unlisted':raise ValueError('unlisted Studio visibility required')
    if setup.get('created') is not True or setup.get('description_readback_verified') is not True:raise ValueError('signed setup association required')
    if observed.get('channel_association')!='signed-setup-and-current-studio' or observed.get('setup_receipt')!=trial['event_setup']:raise ValueError('signed setup association required')
    description=observed.get('description')
    if not isinstance(description,str) or trial['audience_credit'] not in description or 'GPL-3.0-or-later' not in description or 'original stereo music' not in description.casefold():raise ValueError('Studio audience credit missing')
    if not 0<=now-utc(observed['observed_at'])<=150:raise ValueError('fresh Studio readback required')
    if observed.get('evidence')!=trial['studio_evidence']:raise ValueError('Studio evidence binding mismatch')
    for binding in trial['studio_evidence'].values():
        if sha(binding['path'])!=binding['sha256']:raise ValueError('Studio evidence binding mismatch')
    return {'observed_at':utc(observed['observed_at']),'description_sha256':hashlib.sha256(description.encode()).hexdigest()}


def validate_ingest_observation(trial,digest,preimport,startup,observed,state,now=None):
    now=time.time() if now is None else now
    expected=trial['destination']
    for evidence in [preimport,startup]:
        if evidence.get('proposal_sha256')!=digest:raise ValueError('current production startup required')
    if type(preimport.get('controller_pid')) is not int or preimport['controller_pid']<=0 or preimport.get('verified_before_imports') is not True:raise ValueError('current production startup required')
    if preimport.get('studio_preflight_sha256')!=trial['studio_preflight']['sha256'] or preimport.get('controller_sha256')!=trial['controller']['sha256']:raise ValueError('current production startup required')
    if preimport.get('studio_preflight_verified') is not True or preimport.get('public_credit_verified') is not False or startup.get('validated') is not True:raise ValueError('actual first-frame startup required')
    if startup.get('controller_pid')!=preimport.get('controller_pid'):raise ValueError('current production startup required')
    ack=startup.get('first_ack',{})
    if type(ack.get('sequence')) is not int or ack['sequence']!=0 or ack.get('pts_us')!=0 or not isinstance(ack.get('lag_ms'),(int,float)) or not 0<=ack['lag_ms']<=2000:raise ValueError('actual first-frame startup required')
    worker=startup.get('worker',{});registered=worker.get('state',{})
    if worker.get('unit')!=trial['unit']['name'] or not re.fullmatch('[a-f0-9]{32}',registered.get('InvocationID','')):raise ValueError('current ingest invocation required')
    if state.get('ActiveState')!='active' or state.get('SubState')!='running' or state.get('InvocationID')!=registered['InvocationID'] or state.get('MainPID')!=registered.get('MainPID'):raise ValueError('current ingest invocation required')
    if observed.get('schema')!=1 or observed.get('source')!='authenticated-studio-browser' or observed.get('ingest_received') is not True:raise ValueError('actual Studio ingest required')
    for key in ['event_id','channel_id','studio_url']:
        if observed.get(key)!=expected[key]:raise ValueError('Studio ingest identity mismatch')
    for key in ['event_id','channel_id']:
        if preimport.get(key)!=expected[key]:raise ValueError('Studio ingest identity mismatch')
    if observed.get('worker_invocation')!=registered['InvocationID']:raise ValueError('current ingest invocation required')
    at=utc(observed['observed_at'])
    if not preimport['checked_at']<=at<=now or now-at>150:raise ValueError('fresh Studio ingest required')
    return {'controller_pid':preimport['controller_pid'],'worker_invocation':registered['InvocationID']}


def write_exclusive_json(path,value):
    with open(path,'x') as stream:
        os.chmod(path,0o600);json.dump(value,stream)


def process_starttime(pid):
    value=Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19]
    if not value.isdigit():raise ValueError('controller process identity required')
    return value


def request_controller_stop(trial,config,digest):
    receipt=read_json(trial['launcher']['receipt']);pid=receipt.get('controller_pid')
    if receipt.get('proposal_sha256')!=digest or type(pid) is not int or pid<=0 or receipt.get('controller_sha256')!=trial['controller']['sha256']:raise ValueError('controller process identity required')
    # Pin the exact process before checking /proc, so PID reuse cannot redirect
    # the signal to an unrelated process. No process group or broad unit stop.
    fd=os.pidfd_open(pid,0)
    try:
        base=Path('/proc/'+str(pid));launcher=config['live_launcher']
        if process_starttime(pid)!=receipt.get('controller_starttime_ticks'):raise ValueError('controller process identity required')
        uid_line=next(line for line in (base/'status').read_text().splitlines() if line.startswith('Uid:'))
        if any(value!=str(os.getuid()) for value in uid_line.split()[1:]):raise ValueError('controller process identity required')
        if (base/'exe').resolve()!=Path(launcher['node']).resolve() or sha(base/'exe')!=config['sources'][launcher['node']]:raise ValueError('controller process identity required')
        actual=(base/'cmdline').read_bytes().split(b'\0');expected=[launcher['node'],'--max-old-space-size=256',launcher['controller'],trial['configuration']['path']]
        if actual!=[value.encode() for value in expected]+[b'']:raise ValueError('controller process identity required')
        signal.pidfd_send_signal(fd,signal.SIGTERM)
    finally:os.close(fd)


def verify_post_ingest_public(trial,config,digest):
    require_verification_order(trial,config)
    files=trial['post_ingest_verification']
    preimport=read_json(trial['launcher']['receipt']);startup=read_json(config['output']+'/live-startup.json');observed=read_json(files['studio_observation'])
    for key,name in [('state','studio-ingest-state.txt'),('screenshot','studio-ingest.png')]:
        binding=observed.get('evidence',{}).get(key,{})
        if binding.get('path')!=config['output']+'/'+name or sha(binding['path'])!=binding.get('sha256'):raise ValueError('actual Studio ingest evidence required')
    shown=subprocess.run(['/usr/bin/systemctl','--user','show',trial['unit']['name'],'-pActiveState','-pSubState','-pMainPID','-pInvocationID'],capture_output=True,timeout=5,check=True)
    if len(shown.stdout)>4096:raise ValueError('unit evidence bound')
    state=dict(line.split('=',1) for line in shown.stdout.decode().splitlines())
    identity=validate_ingest_observation(trial,digest,preimport,startup,observed,state)
    record={'proposal_sha256':digest,'event_id':trial['destination']['event_id'],'channel_id':trial['destination']['channel_id'],**identity}
    # Reserve the one read BEFORE touching the network. A failed read is consumed.
    write_exclusive_json(files['intent'],{**record,'started_at':time.time()})
    try:
        credit_hash=verify_public_credit(trial)
    except BaseException:
        write_exclusive_json(files['receipt'],{**record,'verified':False,'reason':'public-verification-refused','checked_at':time.time()})
        raise
    write_exclusive_json(files['receipt'],{**record,'verified':True,'description_sha256':credit_hash,'checked_at':time.time()})


def shutdown_reserve(config):
    # Data only, hash-checked before parsing; never import project code here.
    path=config['shutdown_budget'];raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=config['sources'][path]:raise ValueError('shutdown budget changed')
    budget=json.loads(raw)
    if budget['schema']!=1:raise ValueError('unsupported shutdown budget')
    totals=[]
    for branch in ['success','failure']:
        values=[budget[key] for key in budget[branch]]
        if not values or any(type(value) is not int or value<=0 for value in values):raise ValueError('invalid shutdown operation')
        totals.append(sum(values))
    reserve=max(totals)
    if not 0<reserve<=150000:raise ValueError('shutdown exceeds finalisation limit')
    return reserve/1000


def report_refusal(error, progress, stream):
    # Never print arbitrary exception text, URLs, subprocess output or locals:
    # those can contain credentials. Source locations and fixed reasons suffice.
    safe_reasons = {
        'wrong public event', 'audience credit missing',
        'public event description unavailable', 'public event redirect refused',
        'public event read failed', 'public event page bound',
        'public event metadata unavailable', 'fresh Studio readback required',
        'Studio audience credit missing', 'Studio event or setting mismatch',
        'actual Studio ingest required', 'current ingest invocation required',
        'actual Studio evidence required', 'signed setup association required',
        'current production startup required', 'actual first-frame startup required',
        'fresh Studio ingest required', 'controller process identity required',
        'unlisted Studio visibility required', 'Studio evidence binding mismatch',
        'Studio ingest identity mismatch', 'actual Studio ingest evidence required',
        'explicit Studio-first production approval required',
        'exact post-ingest evidence paths required', 'exact Studio evidence required',
        'manual Go live and automatic stop required', 'evidence JSON bound',
        'evidence binding changed', 'unit evidence bound',
        'production preflight whole deadline', 'production window closed',
        'insufficient preflight and shutdown window',
    }
    kinds = {'ValueError', 'RuntimeError', 'TimeoutError', 'HTTPError',
             'URLError', 'JSONDecodeError', 'FileExistsError', 'FileNotFoundError',
             'PermissionError', 'CalledProcessError', 'TimeoutExpired',
             'KeyboardInterrupt', 'SystemExit'}
    kind = type(error).__name__
    result = {'phase': progress.get('phase', 'startup'),
              'error_type': kind if kind in kinds else 'OtherError'}
    if type(error) in (ValueError, RuntimeError, TimeoutError) and str(error) in safe_reasons:
        result['reason'] = str(error)
    trace = error.__traceback__
    while trace:
        if trace.tb_frame.f_code.co_filename == __file__:
            result['location'] = {'function': trace.tb_frame.f_code.co_name,
                                  'line': trace.tb_lineno}
        trace = trace.tb_next
    print('Production bootstrap refused: ' + json.dumps(result, ensure_ascii=True), file=stream)


def read_authenticated_trial(progress):
    progress['phase'] = 'configuration'
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode) or sys.flags.optimize:
        raise RuntimeError('isolated no-site non-optimised bootstrap required')
    public_mode=len(sys.argv)==3 and sys.argv[1]=='--verify-public-after-ingest'
    if not public_mode and len(sys.argv)!=2:raise ValueError('exact bootstrap mode required')
    config_path=Path(sys.argv[2] if public_mode else sys.argv[1]);raw=config_path.read_bytes()
    if len(raw)>1048576:raise ValueError('configuration bound')
    config=json.loads(raw);proposal=Path(config['live_production']['proposal'])
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    if proposal.parent!=home/'.cursor/config/action-proposals' or proposal.is_symlink() or proposal.resolve()!=proposal:
        raise ValueError('canonical production proposal required')
    before=proposal.read_bytes()
    if len(before)>1048576:raise ValueError('proposal bound')
    env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON') and k not in ('NODE_OPTIONS','NODE_PATH')}
    verifier=str(home/'.agents/skills/ops-security/scripts/action-approval-gui')
    progress['phase'] = 'signature-verification'
    checked=subprocess.run([verifier,'--verify',str(proposal)],capture_output=True,timeout=20,check=True,env=env)
    match=re.search(rb'^VERIFIED_PROPOSAL_SHA256=([a-f0-9]{64})$',checked.stdout,re.MULTILINE)
    if not match or proposal.read_bytes()!=before:raise ValueError('production signature required')
    progress['phase'] = 'authority-and-configuration'
    grant=json.loads(before);trial=grant['resources']['native_live_trial'];digest=match[1].decode()
    if grant['proposal_sha256']!=digest or grant['authority']['signature_namespace']!='briar-ambient-native-live-trial':raise ValueError('exact production grant required')
    actor={'host':socket.gethostname(),'user':pwd.getpwuid(os.getuid()).pw_name,'uid':os.getuid(),'subject':config['execution_subject']}
    if trial['actor']!=actor or grant['authority']['subject']!=actor['subject']:raise ValueError('wrong production actor')
    if trial['configuration']!={'path':str(config_path),'sha256':hashlib.sha256(raw).hexdigest()}:raise ValueError('configuration changed')
    if trial['source_closure']!=config['sources']:raise ValueError('exact source closure required')
    return config_path,raw,config,grant,trial,digest,public_mode,env


def main(progress=None):
    progress = {} if progress is None else progress
    # Never signal a workload using unauthenticated configuration. Once the
    # signature, actor and exact configuration are established, EVERY later
    # public-mode refusal must request verified owned-controller cleanup.
    selected=read_authenticated_trial(progress)
    config_path,raw,config,grant,trial,digest,public_mode,env=selected
    try:
        return run_authenticated_trial(*selected,progress)
    except BaseException:
        signal.setitimer(signal.ITIMER_REAL,0)
        if public_mode:
            try:request_controller_stop(trial,config,digest)
            except BaseException:print('Owned controller stop could not be verified; reconcile exact unit cleanup',file=sys.stderr)
        raise
    finally:signal.setitimer(signal.ITIMER_REAL,0)


def run_authenticated_trial(config_path,raw,config,grant,trial,digest,public_mode,env,progress):
    reserve=shutdown_reserve(config)
    preflight_end=time.monotonic()+min(150,utc(trial['cutoff_utc'])-time.time()-reserve)
    def expired(*_):raise TimeoutError('production preflight whole deadline')
    remaining=preflight_end-time.monotonic()
    if remaining<=0:raise ValueError('insufficient preflight and shutdown window')
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,remaining)
    if trial['configuration']!={'path':str(config_path),'sha256':hashlib.sha256(raw).hexdigest()}:raise ValueError('configuration changed')
    if trial['source_closure']!=config['sources']:raise ValueError('exact source closure required')
    launcher=config['live_launcher']
    if trial['launcher']!=launcher or launcher['path']!=str(Path(__file__).absolute()):raise ValueError('exact signed launcher required')
    if launcher['receipt']!=config['output']+'/pre-import-verified.json':raise ValueError('owned pre-import receipt required')
    if launcher['controller']!=trial['controller']['path'] or config['sources'].get(launcher['controller'])!=trial['controller']['sha256']:raise ValueError('exact controller required')
    progress['phase'] = 'source-closure'
    verify_closure(config['sources'])
    if config['sources'][launcher['path']]!=launcher['sha256']:raise ValueError('signed bootstrap digest mismatch')
    for path in [launcher['path'],launcher['controller'],launcher['node']]:
        if path not in config['sources']:raise ValueError('launch executable outside signed closure')
    def bound(value):
        if isinstance(value,dict):
            if 'path' in value and 'sha256' in value and sha(value['path'])!=value['sha256']:raise ValueError('grant binding changed')
            for item in value.values():bound(item)
        elif isinstance(value,list):
            for item in value:bound(item)
    progress['phase'] = 'recursive-grant-bindings'
    bound(grant)
    progress['phase'] = 'production-window-and-gates'
    if not utc(trial['start_not_before_utc'])<=time.time()<utc(trial['cutoff_utc'])<=utc(grant['authority']['expires_at']):raise ValueError('production window closed')
    if trial['maximum_seconds_including_shutdown']!=600 or trial['automatic_restart'] is not False or utc(trial['cutoff_utc'])-utc(trial['start_not_before_utc'])>600:raise ValueError('finite supervised trial required')
    if trial['source_review_and_required_ci_passed'] is not True or trial['protected_integration_complete'] is not True:raise ValueError('final delivery gates required')
    if trial['network_change_approved'] is not True or not trial.get('posture_review'):raise ValueError('exact production network review required')
    window=grant['resources']['source_window']['current_window']
    if not time.time()<utc(window['restore_start_at'])<=utc(window['expires_at']) or utc(trial['cutoff_utc'])+reserve>=utc(window['restore_start_at']):raise ValueError('source restoration overlaps trial')
    require_verification_order(trial,config)
    if public_mode:
        progress['phase']='post-ingest-public-credit'
        remaining=min(10,preflight_end-time.monotonic())
        if remaining<=0:raise ValueError('insufficient preflight and shutdown window')
        signal.setitimer(signal.ITIMER_REAL,remaining)
        verify_post_ingest_public(trial,config,digest)
        return
    progress['phase']='studio-preflight'
    try:studio=verify_studio_preflight(trial)
    finally:signal.setitimer(signal.ITIMER_REAL,0)
    remaining=preflight_end-time.monotonic()
    if remaining<=0:raise ValueError('insufficient preflight and shutdown window')
    # This receipt is bookkeeping within the trusted desktop, NOT authority.
    progress['phase'] = 'exclusive-pre-import-receipt'
    with open(launcher['receipt'],'x') as stream:
        os.chmod(launcher['receipt'],0o600)
        json.dump({'proposal_sha256':digest,'controller_pid':os.getpid(),'controller_starttime_ticks':process_starttime(os.getpid()),'controller_sha256':config['sources'][launcher['controller']],'verified_before_imports':True,
                   'studio_preflight_verified':True,'studio_preflight_sha256':trial['studio_preflight']['sha256'],'studio_readback_at':studio['observed_at'],
                   'public_credit_verified':False,'event_id':trial['destination']['event_id'],'channel_id':trial['destination']['channel_id'],
                   'studio_description_sha256':studio['description_sha256'],'checked_at':time.time()},stream)
    progress['phase'] = 'controller-exec'
    os.execve(launcher['node'],[launcher['node'],'--max-old-space-size=256',launcher['controller'],str(config_path)],env)


if __name__=='__main__':
    progress = {'phase': 'startup'}
    try:main(progress)
    except BaseException as error:
        report_refusal(error, progress, sys.stderr)
        raise SystemExit(1)
