# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Finite local original receiver/media helper. No credentials or networking.
import datetime
import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
if sys.flags.optimize:
 raise RuntimeError('Python optimisation is forbidden for media admission')


def install_pyav_imports(config):
    site=Path(config['pyav_site'])
    sources=config['sources']
    assert site.is_absolute() and str(site/'av/__init__.py') in sources
    assert not any(n=='av' or n.startswith('av.') for n in sys.modules), 'PyAV imported before admission'
    def verified(path):
        raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==sources[str(path)], 'PyAV import drift'
        return raw
    class BoundSource(importlib.abc.Loader):
        def __init__(self,path):self.path=path
        def create_module(self,spec):return None
        def exec_module(self,module):
            exec(compile(verified(self.path),str(self.path),'exec'),module.__dict__)
    class BoundPyAV(importlib.abc.MetaPathFinder):
        def find_spec(self,fullname,path=None,target=None):
            if fullname!='av' and not fullname.startswith('av.'):return None
            base=site.joinpath(*fullname.split('.'))
            # Match Python's package-first/native-extension-before-source order.
            suffixes=[*importlib.machinery.EXTENSION_SUFFIXES,'.py']
            candidates=[(base/('__init__'+s),True) for s in suffixes]
            candidates.extend((Path(str(base)+s),False) for s in suffixes)
            for candidate,package in candidates:
                if str(candidate) not in sources:continue
                verified(candidate)
                loader=BoundSource(candidate) if candidate.suffix=='.py' else importlib.machinery.ExtensionFileLoader(fullname,str(candidate))
                return importlib.util.spec_from_file_location(fullname,candidate,loader=loader,
                    submodule_search_locations=[str(base)] if package else None)
            raise ModuleNotFoundError('Unbound PyAV module: '+fullname)
    finder=BoundPyAV();sys.meta_path.insert(0,finder);return finder


def load(config):
    assert os.getuid()==1000
    assert sys.dont_write_bytecode and sys.pycache_prefix=='/proc/ambient-room-no-bytecode', 'bytecode cache lookup must be disabled before imports'
    assert not Path(sys.pycache_prefix).exists(), 'unexpected bytecode cache directory'
    assert config['local_admission'] is True
    for path, digest in config['sources'].items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest, path
    # -I -S prevents startup hooks; the finder admits only signed PyAV modules,
    # never the site directory, unlisted modules, .pth hooks or bytecode.
    install_pyav_imports(config)
    work=Path(config['worktree'])
    sys.path.insert(0,str(work/'scripts/guest'))
    import browser_room_transport as transport
    spec=importlib.util.spec_from_file_location('original_peer',work/'scripts/guest/browser-room-peer.py')
    original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    original.require=transport.require;original.sha=transport.sha
    original.write_packet=transport.write_packet
    return original, transport


def check_deadline(config):
    assert time.monotonic_ns()//1000<int(config['local_deadline_us']), 'local whole deadline'
    assert time.time()<datetime.datetime.fromisoformat(config['expires_at'].replace('Z','+00:00')).timestamp(), 'absolute expiry'


def accept(config, original, transport, stage, *, writer_factory=None):
    receiver=None;anchor=None;pending=None;output=sys.stdout.buffer
    # The recording path remains the default. A separately authorised live
    # entrypoint can inject a synchronous packet writer, never an encode-only
    # acknowledgement or a background queue which hides network backpressure.
    writer = writer_factory() if writer_factory else (stage/'results/actual.h264').open('xb',buffering=0)
    with writer as video:
        transport.write_packet(output,{'schema':1,'kind':'local_ready','pid':os.getpid(),'mono_us':time.monotonic_ns()//1000})
        while True:
            check_deadline(config)
            h,payload=transport.read_packet(sys.stdin.buffer)
            if h.get('kind')=='prepare_live':
                assert writer_factory and receiver is None and anchor is None and pending is None
                assert 0<len(payload)<=4096
                video.prepare(payload)
                check_deadline(config)
                transport.write_packet(output,{'schema':1,'kind':'local_live_prepared','header_sha256':hashlib.sha256(payload).hexdigest(),'frames':0})
            elif h.get('kind')=='begin':
                assert receiver is None and pending is None and not payload
                assert not writer_factory or config['mode']!='native-ten-minute-10fps' or video.startup_ready
                origin=int(h['origin_us'])/1000000
                assert 0<=time.monotonic()-origin<=2
                receiver=transport.VideoReceiver(config['renderer_binding_sha256'],origin,mode=config['mode'])
                anchor=(time.time(),time.monotonic())
                signal.setitimer(signal.ITIMER_REAL,min(602,(int(config['local_deadline_us'])-time.monotonic_ns()//1000)/1000000))
                transport.write_packet(output,{'schema':1,'kind':'local_begun','origin_us':h['origin_us']})
            elif h.get('kind')=='local_observation':
                assert receiver is not None and anchor is not None and pending is None
                assert 0<len(payload)<=16384
                pending=(h['video'],payload)
            elif h.get('kind')=='local_video':
                assert receiver is not None and anchor is not None
                assert abs((time.time()-anchor[0])-(time.monotonic()-anchor[1]))<=.001, 'local clock discontinuity'
                assert pending is not None and pending[0]==h['video'], 'matched observation packet required'
                observation=pending[1];encoded=payload;pending=None
                assert 0<len(encoded)<=transport.MAX_ENCODED_BYTES
                assert receiver.remember(observation,time.time()*1000)==h['video']['observation_sha256']
                ack=receiver.admit(h['video'],encoded,now_ms=time.time()*1000,mono=time.monotonic(),connected=h['connected'])
                # Actual original receiver acceptance AND incremental writer acceptance.
                # Merely encoding a frame never releases its slot.
                if writer_factory:
                    assert video.write_frame(h['video'],encoded)==len(encoded)
                    # Network muxing may have blocked. Check the original
                    # clocks/deadline and lag AGAIN before releasing the slot.
                    check_deadline(config)
                    assert abs((time.time()-anchor[0])-(time.monotonic()-anchor[1]))<=.001, 'local clock discontinuity'
                    assert receiver.remember(observation,time.time()*1000)==h['video']['observation_sha256']
                    lag_ms=(time.monotonic()-origin-h['video']['pts_us']/1000000)*1000
                    assert 0<=lag_ms<=2000, 'live writer lag'
                    ack['lag_ms']=lag_ms
                else:
                    assert video.write(encoded)==len(encoded)
                if receiver.sequence==receiver.limits['frames']:
                    signal.setitimer(signal.ITIMER_REAL,min(150,(int(config['local_deadline_us'])-time.monotonic_ns()//1000)/1000000))
                transport.write_packet(output,{'schema':1,'kind':'local_ack','ack':ack})
            elif h.get('kind')=='finish':
                assert not payload and receiver is not None and pending is None
                receipt=receiver.finish(h['frames'])
                if writer_factory:
                    video.finish(h['frames'])
                    check_deadline(config)
                else:
                    video.flush();os.fsync(video.fileno())
                original.save(stage/'results/admission.json',{'complete':True,**receipt,'source_admitted':True,'actual_media_acceptance':False})
                transport.write_packet(output,{'schema':1,'kind':'local_complete','result':receipt})
                return
            else:raise ValueError('unknown local media operation')


def main():
    assert sys.flags.isolated and sys.flags.no_site, 'isolated no-site startup required'
    mode,config_path=sys.argv[1:];assert mode in ('--prepare','--accept','--finalise')
    config=json.loads(Path(config_path).read_bytes())
    check_deadline(config)
    def interrupted(*_):raise TimeoutError('local media deadline or stop')
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGALRM,interrupted)
    left=(int(config['local_deadline_us'])-time.monotonic_ns()//1000)/1000000
    phase_left=150
    if mode=='--prepare':
        phase_left=left-(180 if config['mode']=='diagnostic' else 780)+150
    if mode=='--finalise' and 'finalisation_deadline_us' in config:
        phase_left=(int(config['finalisation_deadline_us'])-time.monotonic_ns()//1000)/1000000
    assert phase_left>0, 'original phase deadline exceeded'
    signal.setitimer(signal.ITIMER_REAL,min(left,phase_left,150))
    original,transport=load(config);stage=Path(config['media_stage'])
    if mode=='--prepare':
        metadata=original.prepare_audio(stage,mode=config['mode'])
        print(json.dumps({'complete':True,'phase':'audio-prepared','accepted_audio_sha256':metadata['accepted_audio_sha256']}),flush=True)
    elif mode=='--accept':accept(config,original,transport,stage)
    else:
        frames=transport.qualification_limits(config['mode'])['frames']
        admission=json.loads((stage/'results/admission.json').read_bytes())
        assert admission['complete'] and admission['frames']==frames
        result=original.mux_decode(stage,frames,mode=config['mode'])
        original.save(stage/'results/media.json',{'complete':True,**result})
        print(json.dumps({'complete':True,'phase':'combined-media-full-decode',**result}),flush=True)


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'complete':False,'error_class':type(error).__name__,'error':str(error)[:1000]}),file=sys.stderr,flush=True)
        raise SystemExit(1)
