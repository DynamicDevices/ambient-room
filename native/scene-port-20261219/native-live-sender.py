# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Finite RTMPS packet-copy sink for the original native frame receiver.

No renderer, encoder, source fallback, retry or credential command-line option.
This entrypoint MUST NOT run under the development workflow approval. It
requires a separate signed exact production proposal, frozen configuration and
the exact independently bounded production unit before touching a credential.
"""
import datetime
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import pwd
import re
import resource
import signal
import socket
import stat
import subprocess
import sys
import time
if sys.flags.optimize:
    raise RuntimeError('Python optimisation is forbidden for live admission')

VERIFIER=str(Path(pwd.getpwuid(os.getuid()).pw_dir)/'.agents/skills/ops-security/scripts/action-approval-gui')
INGEST='a.rtmps.youtube.com'
CA_FILE='/etc/ssl/certs/ca-certificates.crt'
CREDIT='h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/'


def unit_cpu_contract(unit):
    percent=unit.get('cpu_quota_percent',100)
    assert type(percent) is int and percent in (100,200), 'exact signed CPU allowance required'
    assert unit['properties']['CPUQuotaPerSecUSec']==str(percent//100)+'s'
    return percent


def require_cpu_max(raw,percent):
    assert type(percent) is int and percent in (100,200)
    fields=raw.split()
    assert len(fields)==2 and all(value.isascii() and value.isdecimal() for value in fields)
    quota,period=map(int,fields)
    assert quota>0 and period>0 and quota==period*(percent//100), 'kernel CPU allowance mismatch'


def require_unit_properties(actual,expected):
    for key,value in expected.items():
        if key=='RestrictAddressFamilies':
            assert isinstance(actual[key],str) and isinstance(value,str)
            assert actual[key].strip() and value.strip()
            assert set(actual[key].split())==set(value.split()),key
        else:
            assert actual[key]==value,key


def fixed_libav_reason(error):
    # PyAV can retain the final libav error even with AV_LOG_QUIET. Consume
    # only that existing record in memory: never enable logging/capture, keep
    # raw text, stringify the exception, or publish a URL/component supplied
    # by libav. Missing/unrecognised evidence remains explicitly unknown.
    try:
        log=getattr(error,'log',None)
    except Exception:
        return 'unavailable'
    if not isinstance(log,tuple) or len(log)!=3:return 'unavailable'
    level,component,message=log
    if type(level) is not int or type(component) is not str or type(message) is not str:return 'unavailable'
    # Non-blocking output reduction only, not a new execution/acceptance cap.
    if len(component)>128 or len(message)>4096:return 'unclassified'
    component=component.lower().strip();message=message.lower().strip()
    if component in ('rtmp','rtmps'):
        if message.startswith('server error:'):return 'rtmp-server-error'
        if message.startswith('handshake failed'):return 'rtmp-handshake-error'
    if component=='tls':
        if message.startswith(('peer certificate cannot be authenticated','certificate verification failed')):return 'tls-certificate-error'
        if message.startswith(('tls handshake failed','error in the pull function','error in the push function')):return 'tls-transport-error'
    if component=='tcp':
        if message.startswith('failed to resolve hostname'):return 'dns-resolution-error'
        if message.startswith('connection timed out'):return 'connection-timeout'
        if message.startswith('connection refused'):return 'connection-refused'
    if component=='flv':
        if message.startswith('dimensions not set'):return 'flv-dimensions-missing'
        if message.startswith('invalid extradata'):return 'flv-extradata-invalid'
    return 'unclassified'


class HeaderPreparationFailure(OSError):
    def __init__(self,error,elapsed_ms):
        number=error.errno
        if type(number) is not int or not -(2**31)<=number<2**31:number=None
        super().__init__(number,'redacted live header refusal')
        self.elapsed_ms=elapsed_ms
        self.libav_reason=fixed_libav_reason(error)


def safe_failure_record(error):
    # Fixed categories, numeric errno and lines from THIS bound source only.
    # Never serialize exception text/class names, traceback frames, locals,
    # paths, filenames, library logs or credential-bearing libav errors.
    port=Path(__file__).resolve().parent
    guest=port.parent.parent/'scripts/guest'
    # Exact first-party paths only; output contains fixed labels, never paths.
    sites={str(port/'local-media-peer.py'):'local-admission',
           str(guest/'browser_room_transport.py'):'transport',
           str(guest/'browser-room-peer.py'):'original-peer',
           str(guest/'browser_qualification_media.py'):'media'}
    def safe_fields(value):
        line=None
        site=None
        trace=value.__traceback__
        while trace is not None:
            if trace.tb_frame.f_code.co_filename==__file__:
                line=trace.tb_lineno
                site=None
            elif trace.tb_frame.f_code.co_filename in sites:
                site={'module':sites[trace.tb_frame.f_code.co_filename],'line':trace.tb_lineno}
            trace=trace.tb_next
        kind='other'
        for cls,label in [(TimeoutError,'timeout'),(MemoryError,'memory'),
                          (AssertionError,'assertion'),(OSError,'os'),(ValueError,'value')]:
            if isinstance(value,cls):kind=label;break
        number=value.errno if isinstance(value,OSError) else None
        if type(number) is not int or not -(2**31)<=number<2**31:number=None
        fields={'source_line':line,'error_kind':kind,'errno':number}
        if site is not None:fields['failure_site']=site
        if isinstance(value,HeaderPreparationFailure):
            fields['operation']='rtmps-flv-header-preparation'
            fields['operation_elapsed_ms']=value.elapsed_ms
            fields['libav_reason']=value.libav_reason
        return fields
    record={'complete':False,'phase':'native-live-sender',
            'error':'refused-or-stopped',**safe_fields(error)}
    # At most one explicit cause; no unbounded exception-chain traversal.
    if error.__cause__ is not None:record['cause']=safe_fields(error.__cause__)
    return record


def emit_failure_record(failure_fd,error):
    record=safe_failure_record(error)
    details={key:record[key] for key in ('source_line','error_kind','errno','failure_site','cause','operation','operation_elapsed_ms','libav_reason') if key in record}
    # Keep the fixed wire prefix covered by the mandatory logging safety gate.
    os.write(failure_fd,b'{"complete":false,"phase":"native-live-sender","error":"refused-or-stopped",'+
             json.dumps(details,separators=(',',':')).encode('ascii')[1:]+b'\n')


def shutdown_reserve(config):
    path=config['shutdown_budget'];raw=Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==config['sources'][path], 'shutdown budget changed'
    budget=json.loads(raw);assert budget['schema']==1
    totals=[]
    for branch in ['success','failure']:
        values=[budget[key] for key in budget[branch]]
        assert values and all(type(value) is int and value>0 for value in values)
        totals.append(sum(values))
    reserve=max(totals);assert 0<reserve<=150000
    return reserve/1000


def require_signed_ca(trial,sources):
    ca=trial['ca_file']
    assert ca['path']==CA_FILE
    assert isinstance(ca['sha256'],str) and re.fullmatch(r'[a-f0-9]{64}',ca['sha256'])
    assert sources[CA_FILE]==ca['sha256']


def regular_bytes(path, maximum):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as source:
        info=os.fstat(source.fileno())
        assert stat.S_ISREG(info.st_mode) and info.st_size<=maximum
        data=source.read(maximum+1)
        assert len(data)==info.st_size and len(data)<=maximum
        return data,info


def utc(value):
    assert isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z',value), 'explicit absolute UTC required'
    parsed=datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
    assert parsed.utcoffset()==datetime.timedelta(0)
    return parsed.timestamp()


def timespan(value):
    # systemctl formats RuntimeMaxUSec as e.g. "9min 50s", not a raw
    # microsecond integer. Reject unknown/infinite representations.
    scales={'us':.000001,'ms':.001,'s':1,'min':60,'h':3600,'d':86400}
    parts=re.findall(r'(\d+(?:\.\d+)?)(us|ms|min|s|h|d)',value)
    assert parts and ''.join(n+u for n,u in parts)==value.replace(' ','')
    return sum(float(n)*scales[u] for n,u in parts)


def production_deadline(config,expires_at,cutoff,entered,runtime):
    # Called only after exact production/unit verification. Never min with a
    # DEV preparation timestamp, or restart an already running unit's clock.
    mono=time.monotonic();wall=time.time()
    deadline=min(entered+runtime,mono+cutoff-wall)
    assert entered>0 and entered<=mono<deadline
    config['local_deadline_us']=str(int(deadline*1000000))
    config['live_startup_deadline_us']=str(int(min(entered+150,deadline)*1000000))
    config['expires_at']=expires_at


def authorise(config_path):
    if sys.flags.optimize:
        raise RuntimeError('optimised interpreter is not admitted')
    raw,_=regular_bytes(config_path,1048576)
    config=json.loads(raw);binding=config['live_production']
    path=binding['proposal']
    signed_bytes,_=regular_bytes(path,1048576)
    verifier_env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON') and k not in ('NODE_OPTIONS','NODE_PATH')}
    verification=subprocess.run([VERIFIER,'--verify',path],capture_output=True,timeout=20,check=True,env=verifier_env)
    assert len(verification.stdout)<=4096 and len(verification.stderr)<=4096
    match=re.search(rb'^VERIFIED_PROPOSAL_SHA256=([0-9a-f]{64})$',verification.stdout,re.MULTILINE)
    assert match is not None
    digest=match[1].decode('ascii')
    assert regular_bytes(path,1048576)[0]==signed_bytes
    canonical=subprocess.run(['/usr/bin/jq','-S','.proposal_sha256="'+('0'*64)+'"'],
                             input=signed_bytes,capture_output=True,timeout=5,check=True)
    assert len(canonical.stdout)<=1048576 and hashlib.sha256(canonical.stdout).hexdigest()==digest
    grant=json.loads(signed_bytes)
    assert grant['proposal_sha256']==digest
    authority=grant['authority'];trial=grant['resources']['native_live_trial']
    subject=config['execution_subject'];assert re.fullmatch(r'codex-thread:[a-f0-9-]+',subject)
    assert authority['subject']==subject and authority['signature_namespace']=='briar-ambient-native-live-trial'
    assert trial['actor']=={'host':socket.gethostname(),'user':pwd.getpwuid(os.getuid()).pw_name,'uid':os.getuid(),'subject':subject}
    assert trial['machine_id']['path']=='/etc/machine-id' and re.fullmatch(r'[a-f0-9]{64}',trial['machine_id']['sha256'])
    assert trial['configuration']=={'path':str(Path(config_path).absolute()),'sha256':hashlib.sha256(raw).hexdigest()}
    assert trial['entrypoint']=={'path':str(Path(__file__).absolute()),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    assert trial['source_closure']==config['sources']
    installed=grant['resources']['local_media_placement']['installed_pyav']
    assert installed['version']=='19.1.0' and Path(sys.executable).resolve()==Path(installed['python']['path']).resolve()
    config['_live_pyav']=installed
    assert trial['source_review_and_required_ci_passed'] is True and trial['protected_integration_complete'] is True
    destination=trial['destination']
    assert destination['visibility']=='unlisted' and destination['ingestion_host']==INGEST and destination['port']==443
    assert destination['channel_id'] and destination['event_id']
    assert trial['audience_credit']==CREDIT and trial['accepted_content_and_privacy_preserved'] is True
    credit=json.loads(regular_bytes(trial['launcher']['receipt'],16384)[0])
    assert trial.get('verification_order')=='studio-before-ingest-public-before-go-live' and trial.get('go_live_requires_public_proof') is True
    assert credit['proposal_sha256']==digest and credit['studio_preflight_verified'] is True and credit['public_credit_verified'] is False
    assert credit['studio_preflight_sha256']==trial['studio_preflight']['sha256']
    assert credit['event_id']==trial['destination']['event_id'] and credit['channel_id']==trial['destination']['channel_id']
    assert 0<=time.time()-credit['studio_readback_at']<=150, 'fresh Studio credit readback required before credentials'
    assert trial['maximum_seconds_including_shutdown']==600 and trial['automatic_restart'] is False
    assert trial['network_change_approved'] is True and trial['posture_review']['path']
    now=time.time();cutoff=utc(trial['cutoff_utc'])
    assert utc(trial['start_not_before_utc'])<=now<cutoff<=utc(authority['expires_at'])
    assert cutoff-utc(trial['start_not_before_utc'])<=600
    window=grant['resources']['source_window']['current_window']
    assert now<utc(window['restore_start_at'])<=utc(window['expires_at']) and cutoff+shutdown_reserve(config)<utc(window['restore_start_at']), 'source restoration overlaps trial'
    # Every signed file binding is checked, not just the entrypoint. This also
    # pins the current CA store, review, CI/integration and containment review.
    def bound(value):
        if isinstance(value,dict):
            if 'path' in value and 'sha256' in value:
                h=hashlib.sha256()
                # Existing explicitly pinned tool paths include the installed
                # venv's Python symlink. Pin actual bytes; configuration and
                # credential files separately retain O_NOFOLLOW admission.
                fd=os.open(value['path'],os.O_RDONLY|os.O_CLOEXEC)
                with os.fdopen(fd,'rb') as source:
                    assert stat.S_ISREG(os.fstat(source.fileno()).st_mode)
                    for chunk in iter(lambda:source.read(1048576),b''):h.update(chunk)
                assert h.hexdigest()==value['sha256']
            for item in value.values():bound(item)
        elif isinstance(value,list):
            for item in value:bound(item)
    bound(grant)
    require_signed_ca(trial,config['sources'])
    for source,source_digest in config['sources'].items():
        assert hashlib.sha256(Path(source).read_bytes()).hexdigest()==source_digest
    # An independently bounded, exact production unit is mandatory. The
    # existing AF_UNIX-only development unit is deliberately ineligible.
    unit=trial['unit'];assert unit['name'].endswith('.service')
    cpu_percent=unit_cpu_contract(unit)
    assert unit['properties']['UnsetEnvironment']=='NODE_OPTIONS NODE_PATH'
    assert not any(key in os.environ for key in ('NODE_OPTIONS','NODE_PATH'))
    keys=set(unit['properties'])|{'ControlGroup','ActiveEnterTimestampMonotonic','RuntimeMaxUSec','TimeoutStopUSec'}
    shown=subprocess.run(['/usr/bin/systemctl','--user','show',unit['name'],
                          *['-p'+key for key in sorted(keys)]],capture_output=True,timeout=5,check=True)
    assert len(shown.stdout)<=4096
    actual=dict(line.split('=',1) for line in shown.stdout.decode().splitlines())
    require_unit_properties(actual,unit['properties'])
    assert actual['ActiveState']=='active' and actual['SubState']=='running'
    assert actual['MemoryMax']=='536870912' and actual['MemorySwapMax']=='0' and actual['TasksMax']=='32'
    assert actual['CPUQuotaPerSecUSec']==str(cpu_percent//100)+'s' and actual['KillMode']=='control-group'
    assert actual['Restart']=='no'
    assert actual['LimitCORE']=='0' and resource.getrlimit(resource.RLIMIT_CORE)==(0,0)
    assert set(actual['RestrictAddressFamilies'].split())=={'AF_UNIX','AF_INET','AF_INET6'}
    cgroup=Path('/sys/fs/cgroup')/actual['ControlGroup'].lstrip('/')
    assert actual['ControlGroup'] and (cgroup/'memory.max').read_text().strip()=='536870912'
    assert (cgroup/'memory.swap.max').read_text().strip()=='0' and (cgroup/'pids.max').read_text().strip()=='32'
    require_cpu_max((cgroup/'cpu.max').read_text(),cpu_percent)
    assert ('0::'+actual['ControlGroup']) in Path('/proc/self/cgroup').read_text().splitlines()
    status=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
    assert status['NoNewPrivs'].strip()=='1' and status['Seccomp'].strip()=='2' and int(status['Seccomp_filters'])>=1
    assert all(int(status[key].strip(),16)==0 for key in ('CapEff','CapPrm','CapInh','CapAmb'))
    # Bound the independent unit's remaining deadline as well as Python's
    # timer. A blocked mux or interpreter cannot extend the authorised cutoff.
    remaining=cutoff-time.time();assert 0<remaining<=600
    entered=int(actual['ActiveEnterTimestampMonotonic'])/1000000
    runtime=timespan(actual['RuntimeMaxUSec'])
    stop=timespan(actual['TimeoutStopUSec'])
    assert runtime==unit['runtime_seconds'] and stop==unit['stop_seconds']==10 and runtime+stop<=600
    assert entered+runtime+stop<=time.monotonic()+remaining
    receipt=trial['started_receipt']
    fd=os.open(receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    with os.fdopen(fd,'w') as stream:
        json.dump({'proposal_sha256':digest,'pid':os.getpid(),'started_at':now,'cutoff':cutoff},stream)
        stream.flush();os.fsync(stream.fileno())
    production_deadline(config,authority['expires_at'],cutoff,entered,runtime)
    config['_live_proposal_sha256']=digest
    return config,trial


def record_broadcast_attempt(config,trial):
    # Durable evidence PRECEDES the first credentialed open, including an open
    # failure or a write rejected by post-write source/clock admission. No URL,
    # key, codec exception text or credential path is ever included.
    receipt={'schema':1,'broadcast_attempted':True,
             'proposal_sha256':config['_live_proposal_sha256'],
             'unit':trial['unit']['name'],'event_id':trial['destination']['event_id'],
             'pid':os.getpid()}
    directory=os.open(config['output'],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fd=os.open('broadcast-attempt.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=directory)
        with os.fdopen(fd,'w') as stream:
            json.dump(receipt,stream);stream.flush();os.fsync(stream.fileno())
        os.fsync(directory)
    finally:os.close(directory)


def quiet_native_stderr():
    failure_fd=os.dup(2)
    with open(os.devnull,'wb') as sink:os.dup2(sink.fileno(),2)
    return failure_fd


def require_startup_header(data):
    assert isinstance(data,bytes) and 0<len(data)<=4096
    types=[];nals=[];offset=0
    while offset<len(data):
        n=4 if data[offset:offset+4]==b'\x00\x00\x00\x01' else 3 if data[offset:offset+3]==b'\x00\x00\x01' else 0
        assert n and offset+n<len(data)
        start=offset+n;kind=data[start]&31
        assert not data[start]&128
        assert kind in (7,8), 'codec startup must contain no media frames'
        types.append(kind);offset+=n+1
        while offset<len(data) and data[offset:offset+3]!=b'\x00\x00\x01' and data[offset:offset+4]!=b'\x00\x00\x00\x01':offset+=1
        nals.append(data[start:offset])
    assert 7 in types and 8 in types
    return nals


class StartupBits:
    """Bounded SPS/PPS prefix reader; never decodes or invents a media frame."""
    def __init__(self,nal):
        rbsp=bytearray();zeros=0;encoded=nal[1:]
        for index,value in enumerate(encoded):
            if zeros==2 and value==3:
                assert index+1<len(encoded) and encoded[index+1]<=3
                zeros=0;continue
            rbsp.append(value);zeros=zeros+1 if value==0 else 0
        self.data=bytes(rbsp);self.at=0

    def bits(self,count):
        assert 0<=count<=32 and self.at+count<=len(self.data)*8
        value=0
        for _ in range(count):
            value=(value<<1)|((self.data[self.at//8]>>(7-self.at%8))&1);self.at+=1
        return value

    def ue(self):
        zeros=0
        while self.bits(1)==0:
            zeros+=1;assert zeros<=31
        return (1<<zeros)-1+self.bits(zeros)


def startup_dimensions(header):
    # The owned VAAPI profile is explicitly constrained-baseline, progressive
    # 8-bit 4:2:0. Read its SPS rather than asking a demuxer to discover a frame
    # in a deliberately frame-free stream, or trusting assumed dimensions.
    nals=require_startup_header(header)
    sps=[n for n in nals if n[0]&31==7];pps=[n for n in nals if n[0]&31==8]
    assert len(sps)==len(pps)==1
    bits=StartupBits(sps[0])
    assert bits.bits(8)==66, 'native startup requires the owned baseline profile'
    assert bits.bits(8)&3==0 # reserved_zero_2bits
    bits.bits(8) # level_idc; the exact encoder configuration remains hash-bound
    sps_id=bits.ue();assert sps_id<=31
    assert bits.ue()<=12 # log2_max_frame_num_minus4
    order=bits.ue();assert order in (0,1,2)
    if order==0:assert bits.ue()<=12
    elif order==1:
        bits.bits(1);bits.ue();bits.ue() # signed offsets need no interpretation
        cycle=bits.ue();assert cycle<=255
        for _ in range(cycle):bits.ue()
    assert bits.ue()<=16 # max_num_ref_frames
    bits.bits(1) # gaps_in_frame_num_value_allowed_flag
    width_mbs=bits.ue()+1;height_mbs=bits.ue()+1
    assert width_mbs<=120 and height_mbs<=68
    assert bits.bits(1)==1, 'native startup must remain progressive'
    bits.bits(1) # direct_8x8_inference_flag
    crop=[bits.ue() for _ in range(4)] if bits.bits(1) else [0]*4
    bits.bits(1) # vui_parameters_present_flag; VUI stays in the exact extradata
    width=width_mbs*16-2*(crop[0]+crop[1])
    height=height_mbs*16-2*(crop[2]+crop[3])
    assert (width,height)==(1920,1080), 'codec startup dimensions must be 1920x1080'
    picture=StartupBits(pps[0]);assert picture.ue()<=255 and picture.ue()==sps_id
    return width,height


class LiveWriter:
    """One video access unit and one AAC lookahead; synchronous real mux ACK."""
    def __init__(self,config,trial,original):
        import av
        av.logging.set_level(-8) # AV_LOG_QUIET, including PyAV without a QUIET constant.
        self.av=av;self.config=config;self.trial=trial;self.original=original
        from browser_room_transport import qualification_limits, frame_duration_us
        self.frames=qualification_limits(config['mode'])['frames']
        self.frame_us=frame_duration_us(config['mode']);self.fps=1000000//self.frame_us
        self.output=None;self.audio=None;self.sequence=0;self.audio_count=0
        self.audio_digest=hashlib.sha256();self.pending=None
        self.startup_ready=False;self.startup_header=None

    def __enter__(self):
        try:
            self.audio=self.av.open(str(Path(self.config['media_stage'])/'results/audio-timeline.m4a'))
            assert len(self.audio.streams.audio)==1
            ai=self.audio.streams.audio[0]
            assert ai.codec_context.name=='aac' and ai.codec_context.channels==2 and ai.codec_context.sample_rate==48000
            ai.codec_context.thread_count=1
            self.audio_packets=(p for p in self.audio.demux(ai) if p.size)
            installed=self.config['_live_pyav']
            assert self.av.__version__==installed['version']=='19.1.0'
            assert str(Path(self.av.__file__).resolve())==str(Path(installed['module']['path']).resolve())
            paths={str(Path(module.__file__).resolve()) for name,module in tuple(sys.modules.items())
                   if (name=='av' or name.startswith('av.')) and getattr(module,'__file__',None)}
            for module in tuple(sys.modules.values()):
                cached=getattr(module,'__cached__',None)
                assert not cached or not Path(cached).exists(), 'bytecode cache outside frozen source closure'
            for line in Path('/proc/self/maps').read_text().splitlines():
                fields=line.split(maxsplit=5)
                if len(fields)!=6 or not fields[5].startswith('/'):continue
                path=fields[5]
                if Path(path).name.startswith(('libavcodec','libavformat','libavutil','libswscale','libswresample')):
                    assert not path.endswith(' (deleted)')
                    paths.add(str(Path(path).resolve()))
            for path in paths:
                assert path in self.config['sources'], 'unbound actual PyAV import/library'
                h=hashlib.sha256()
                with open(path,'rb') as source:
                    for chunk in iter(lambda:source.read(1048576),b''):h.update(chunk)
                assert h.hexdigest()==self.config['sources'][path]
            return self
        except BaseException as error:
            try:
                if self.audio is not None:self.audio.close()
            except BaseException as cleanup_error:
                raise error from cleanup_error
            raise

    def prepare(self,header):
        assert self.config['mode']=='native-ten-minute-10fps'
        require_startup_header(header)
        self._open(header,startup=True)

    def begin(self,first):
        # Preserve the separately defined legacy20fps path. Only the new
        # native10 production path can request header-only pre-origin setup.
        assert self.config['mode']!='native-ten-minute-10fps'
        self._open(first,startup=False)

    def _open(self,header,*,startup):
        assert self.output is None and not self.startup_ready and self.sequence==0 and self.audio_count==0
        dimensions=startup_dimensions(header) if startup else None
        ai=self.audio.streams.audio[0]
        with self.av.open(io.BytesIO(header),format='h264',options={'framerate':str(self.fps)}) as video:
            assert len(video.streams.video)==1
            vi=video.streams.video[0]
            if startup:
                width,height=dimensions
                assert vi.codec_context.name=='h264'
                assert vi.codec_context.width in (0,width) and vi.codec_context.height in (0,height)
                vi.codec_context.width=width;vi.codec_context.height=height
                vi.codec_context.pix_fmt='yuv420p';vi.codec_context.extradata=header
            assert vi.codec_context.name=='h264' and vi.codec_context.width==1920 and vi.codec_context.height==1080
            vi.codec_context.thread_count=1
            credential=self.trial['credential']
            assert re.fullmatch(r'[a-zA-Z0-9_-]+',credential['name'])
            assert credential['destination_event_id']==self.trial['destination']['event_id']
            assert Path(credential['path'])==Path(os.environ['CREDENTIALS_DIRECTORY'])/credential['name']
            key,info=regular_bytes(credential['path'],512)
            assert info.st_uid==os.getuid() and stat.S_IMODE(info.st_mode)==0o400
            key=key.strip().decode('ascii')
            assert 4<=len(key)<=256 and all(c.isalnum() or c in '-_' for c in key)
            target='rtmps://'+INGEST+':443/live2/'+key
            assert hashlib.sha256(Path(CA_FILE).read_bytes()).hexdigest()==self.trial['ca_file']['sha256']
            # Never include target, libav exception text or key in any receipt.
            record_broadcast_attempt(self.config,self.trial)
            self.output=self.av.open(target,'w',format='flv',
                options={'tls_verify':'1','ca_file':CA_FILE,'rw_timeout':'2000000','flush_packets':'1','max_interleave_delta':'0'},timeout=(2.,2.))
            del target,key
            self.vo=self.original.copy_stream(self.output,vi)
            self.ao=self.original.copy_stream(self.output,ai)
            if startup:
                # add_stream_from_template copies stream codec parameters, not
                # necessarily our mutations of its input codec context. Apply
                # the SPS-verified values to the actual output before headers.
                self.vo.codec_context.width=width;self.vo.codec_context.height=height
                self.vo.codec_context.pix_fmt='yuv420p'
                self.vo.codec_context.extradata=header
        self.vo.time_base=Fraction(1,1000000)
        # av.open(write) can defer its network/header operation until mux.
        # Force that operation now, before local_begun/the live origin, without
        # sending any packet or claiming a frame acknowledgement.
        if startup:
            started=time.monotonic_ns()
            try:self.output.start_encoding()
            except OSError as error:
                # Preserve actual errno and a fixed reason, not the credential
                # URL or library text. No retry, new timeout or media origin.
                elapsed_ms=(time.monotonic_ns()-started)//1000000
                raise HeaderPreparationFailure(error,elapsed_ms) from error
        self.startup_header=header if startup else None
        self.startup_ready=True
        self.pending=next(self.audio_packets,None)

    def emit_audio(self,before):
        from browser_qualification_media import packet_digest
        while self.pending is not None:
            p=self.pending
            assert p.pts is not None and p.dts is not None and 0<p.size<=16777216
            when=p.dts*p.time_base
            assert 0<=when<600
            if when>=before:return
            packet_digest(self.audio_digest,p)
            p.stream=self.ao;self.output.mux(p);self.audio_count+=1
            self.pending=next(self.audio_packets,None)

    def write_frame(self,header,payload):
        assert header['sequence']==self.sequence and header['pts_us']==self.sequence*self.frame_us and header['duration_us']==self.frame_us
        if self.output is None:
            assert self.sequence==0 and header['keyframe']
            self.begin(payload)
        assert self.startup_ready
        if self.sequence==0:
            assert header['keyframe']
            if self.startup_header is not None:assert payload.startswith(self.startup_header)
        self.emit_audio(Fraction(self.sequence,self.fps))
        packet=self.av.Packet(payload)
        packet.pts=packet.dts=header['pts_us'];packet.duration=self.frame_us
        packet.time_base=Fraction(1,1000000);packet.is_keyframe=header['keyframe'];packet.stream=self.vo
        self.output.mux(packet)
        # Supply this frame's audio immediately, including audio at zero. Do
        # not leave video in libav's interleave queue awaiting the next frame.
        self.emit_audio(Fraction(self.sequence+1,self.fps))
        self.sequence+=1
        return len(payload)

    def finish(self,frames):
        assert frames==self.sequence==self.frames and self.output is not None
        self.emit_audio(Fraction(600))
        expected=json.loads((Path(self.config['media_stage'])/'results/audio.json').read_bytes())
        assert self.pending is None and self.audio_count==28125
        assert self.audio_digest.hexdigest()==expected['packet_payload_digest']
        self.output.close();self.output=None
        self.original.save(Path(self.config['media_stage'])/'results/live-mux.json',{
            'complete':True,'video_frames':self.sequence,'audio_packets':self.audio_count,
            'audio_packet_payload_digest':self.audio_digest.hexdigest(),
            'viewer_playback_verified':False,'listener_acceptance':False})

    def __exit__(self,kind,error,trace):
        cleanup_error=None
        try:
            if self.output is not None:self.output.close()
        except BaseException as failed:
            cleanup_error=failed
        try:
            if self.audio is not None:self.audio.close()
        except BaseException as failed:
            if cleanup_error is None:cleanup_error=failed
        if cleanup_error is not None:
            # A trailer/network close can fail after a mux/admission refusal.
            # Preserve the original failure rather than replacing it with close.
            if error is not None:raise error.with_traceback(trace) from cleanup_error
            raise cleanup_error


def arm_startup_deadline(config):
    # Startup is separately bounded to the ORIGINAL unit origin +150s. accept()
    # switches to its active timer only after a genuine begin, never on loading.
    startup=min(int(config['live_startup_deadline_us']),int(config['local_deadline_us']))
    assert startup>time.monotonic_ns()//1000
    signal.setitimer(signal.ITIMER_REAL,max(.001,(startup-time.monotonic_ns()//1000)/1000000))


def main():
    assert sys.flags.isolated and sys.flags.no_site, 'isolated no-site startup required'
    assert sys.dont_write_bytecode and sys.pycache_prefix=='/proc/ambient-room-no-bytecode'
    assert not Path(sys.pycache_prefix).exists()
    config,trial=authorise(sys.argv[1])
    assert config['mode'] in ('ten-minute-qualification','native-ten-minute-10fps') and config['local_admission'] is True
    def interrupted(*_):raise TimeoutError('finite live stop')
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGALRM,interrupted)
    arm_startup_deadline(config)
    spec=importlib.util.spec_from_file_location('local_peer',Path(__file__).with_name('local-media-peer.py'))
    peer=importlib.util.module_from_spec(spec);spec.loader.exec_module(peer)
    original,transport=peer.load(config)
    peer.accept(config,original,transport,Path(config['media_stage']),writer_factory=lambda:LiveWriter(config,trial,original))


if __name__=='__main__':
    # Suppress the actual native fd BEFORE any libav import/open. Python's
    # logging level alone cannot prevent a library from printing a secret URL.
    # Only the fixed error record may use the retained descriptor.
    failure_fd=quiet_native_stderr()
    try:main()
    except BaseException as error:
        # Only the allowlisted record; never exception text or a traceback.
        emit_failure_record(failure_fd,error)
        raise SystemExit(1)
    finally:os.close(failure_fd)
