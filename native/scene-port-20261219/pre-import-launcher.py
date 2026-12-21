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


def main(progress=None):
    progress = {} if progress is None else progress
    progress['phase'] = 'configuration'
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode) or sys.flags.optimize:
        raise RuntimeError('isolated no-site non-optimised bootstrap required')
    config_path=Path(sys.argv[1]);raw=config_path.read_bytes()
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
    remaining=min(10,preflight_end-time.monotonic())
    if remaining<=0:raise ValueError('insufficient preflight and shutdown window')
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,remaining)
    progress['phase'] = 'public-event-credit'
    try:credit_hash=verify_public_credit(trial)
    finally:signal.setitimer(signal.ITIMER_REAL,0)
    # This receipt is bookkeeping within the trusted desktop, NOT authority.
    progress['phase'] = 'exclusive-pre-import-receipt'
    with open(launcher['receipt'],'x') as stream:
        os.chmod(launcher['receipt'],0o600)
        json.dump({'proposal_sha256':digest,'controller_pid':os.getpid(),'controller_sha256':config['sources'][launcher['controller']],'verified_before_imports':True,
                   'public_credit_verified':True,'event_id':trial['destination']['event_id'],'channel_id':trial['destination']['channel_id'],
                   'description_sha256':credit_hash,'checked_at':time.time()},stream)
    progress['phase'] = 'controller-exec'
    os.execve(launcher['node'],[launcher['node'],'--max-old-space-size=256',launcher['controller'],str(config_path)],env)


if __name__=='__main__':
    progress = {'phase': 'startup'}
    try:main(progress)
    except BaseException as error:
        report_refusal(error, progress, sys.stderr)
        raise SystemExit(1)
