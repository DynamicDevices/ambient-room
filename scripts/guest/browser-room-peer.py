#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""One finite diagnostic reader/mux peer. Never a production entrypoint.

Root-owned closure and FIFOs are prepared by the admitted controller. Only the
original systemd MQTT credential is read; no credential leaves this process.
No listener, broadcaster, retry supervisor or sender operation exists here.
"""
import array
import datetime
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import socket
import stat
import sys
import tempfile
import threading
import time
if sys.flags.optimize:
    raise RuntimeError('Python optimisation is forbidden for source admission')

# The protected stage deliberately has no directory-list permission for the
# worker (0711). FileFinder scans directory names, so normal sibling imports
# cannot work there. Keep that control: load only named, root-frozen files.
def validate_stage(stage):
    info=stage.lstat()
    if (stage.parent!=Path('/var/lib/ambient-room/diagnostics') or info.st_uid!=0
            or not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode)!=0o711):
        raise PermissionError('root-owned execute-only0711 diagnostic stage required')


def admitted_grant(closure):
    current='eb583eea32038786105da1bb2771077860da52265bf1c6c75056e690b2caf644'
    legacy='2617289dd76595aad1b598e2a4d8c02666c8181a92c0a532af7cdea3be4d2078'
    mode=closure.get('mode','diagnostic')
    return (closure.get('subject')=='codex-thread:01a275c5-eaed-7c93-a546-29bc5e3c039e'
            and (mode in ('ten-minute-qualification','native-ten-minute-10fps') and closure.get('proposal_sha256')==current
                 or mode=='diagnostic' and closure.get('proposal_sha256') in (legacy,current)))


def load_frozen_modules(stage):
    validate_stage(stage)
    path=stage/'closure.json';info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o022:
        raise PermissionError('protected closure required')
    closure=json.loads(path.read_bytes())
    if not admitted_grant(closure):
        raise PermissionError('exact diagnostic grant required')
    names=['lamp_state','room_state','lamp_mqtt','room_mqtt','browser_room_transport']
    if closure.get('mode') in ('ten-minute-qualification','native-ten-minute-10fps'):names.append('browser_qualification_media')
    for name in names:
        path=stage/(name+'.py');info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o022 or hashlib.sha256(path.read_bytes()).hexdigest()!=closure['files'][name+'.py']:
            raise PermissionError('frozen module binding changed')
        spec=importlib.util.spec_from_file_location(name,path)
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)


class PeerDeadline:
    """Wall expiry and native-stage monotonic guard, including blocking calls."""
    def __init__(self, expiry, seconds=180):
        self.expiry=expiry
        self.end=time.monotonic()+min(seconds,expiry-time.time()-2)
        self.handler=None

    def remaining(self):
        left=min(self.end-time.monotonic(),self.expiry-time.time()-2)
        if left<=0:
            if self.handler is not None:signal.setitimer(signal.ITIMER_REAL,0)
            raise TimeoutError('diagnostic or signed grant deadline reached')
        return left

    def arm(self):
        self.remaining()
        if signal.getitimer(signal.ITIMER_REAL)!=(0.0,0.0):
            raise RuntimeError('existing process alarm must not be replaced')
        self.handler=signal.getsignal(signal.SIGALRM)
        def check(*_):
            try:self.remaining()
            except TimeoutError:
                signal.setitimer(signal.ITIMER_REAL,0)
                raise
        signal.signal(signal.SIGALRM,check)
        signal.setitimer(signal.ITIMER_REAL,min(.1,self.remaining()),.1)

    def close(self):
        if self.handler is not None:
            signal.setitimer(signal.ITIMER_REAL,0)
            signal.signal(signal.SIGALRM,self.handler)
            self.handler=None


def close_observer(observer, deadline):
    # Capture before close: a client may clear its thread reference on exit.
    thread=getattr(observer.client,'_thread',None)
    deadline.remaining()
    observer.close()
    if thread is not None:
        require(thread is not threading.current_thread(),'observer cannot join its own thread')
        thread.join(timeout=deadline.remaining())
        require(not thread.is_alive(),'original observer thread did not stop')


class AudioCoverage:
    """Decoded AAC coverage, independent of sound energy/peak buckets."""
    def __init__(self):
        self.rate=None;self.end=None;self.samples=0;self.start=None

    def admit(self, frame):
        rate=frame.sample_rate
        require(type(rate) is int and rate>0,'positive decoded audio sample rate required')
        require(self.rate is None or rate==self.rate,'decoded audio sample rate changed')
        require(type(frame.samples) is int and frame.samples>0,'positive decoded audio samples required')
        require(type(frame.pts) is int and frame.time_base is not None and frame.time_base>0,
                'decoded audio timestamp required')
        when=frame.pts*frame.time_base
        # One AAC-LC frame (1024 samples) permits boundary priming/padding;
        # internal frames must remain contiguous to within one sample tick.
        if self.end is None:
            require(0<=when<=Fraction(1024,rate),'decoded audio start outside AAC boundary tolerance')
            self.start=when
        else:
            require(abs(when-self.end)<=Fraction(1,rate),'decoded audio gap or overlapping timestamp')
        self.rate=rate;self.end=when+Fraction(frame.samples,rate);self.samples+=frame.samples

    def finish(self, seconds):
        require(self.rate is not None,'decoded audio coverage missing')
        tolerance=Fraction(1024,self.rate)
        require(self.end>=seconds-tolerance and Fraction(self.samples,self.rate)>=seconds-tolerance,
                'decoded audio coverage incomplete')


class ReconnectProof:
    """Connection generations are captured under the observer condition lock."""
    def __init__(self):
        self.serial=0;self.connect=0;self.disconnect=0;self.uncleared=0
        self.connected_at=0;self.disconnected_at=0

    def note(self, name, cleared=False):
        if name not in ('connect','disconnect'):return
        self.serial+=1
        if name=='connect':self.connect+=1;self.connected_at=self.serial
        else:
            self.disconnect+=1;self.disconnected_at=self.serial
            if not cleared:self.uncleared+=1

    def baseline(self):
        return {'serial':self.serial,'uncleared':self.uncleared}

    def recovered(self, baseline, ready):
        return (ready and self.disconnected_at>baseline['serial']
                and self.connected_at>self.disconnected_at
                and self.uncleared==baseline['uncleared'])


def command_header(header, kind, **fields):
    expected={'schema':1,'kind':kind,**fields}
    require(type(header) is dict and set(header)==set(expected)
            and all(type(header[key]) is type(value) and header[key]==value
                    for key,value in expected.items()),'strict command framing required')


def observer_cleared(observer):
    with observer.state.lock:
        return (not observer.state.connected and not observer.state.current
                and not observer.state.received)


def save(path, value, *, failure=False):
    # Private, same-directory replacement: readers see a whole fsynced receipt,
    # never partially truncated JSON. Do not follow an existing symlink.
    if path.is_symlink():raise OSError('receipt symlink refused')
    if not failure and path.exists():raise FileExistsError(path)
    fd,pending=tempfile.mkstemp(prefix='.'+path.name+'-',dir=path.parent)
    with os.fdopen(fd,'w') as output:
        json.dump(value, output, indent=2, allow_nan=False)
        output.flush();os.fsync(output.fileno())
    if failure:os.replace(pending,path)
    else:
        # link is exclusive even if a target appears after the initial check.
        os.link(pending,path);os.unlink(pending)
    directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)


def complete_result(output, path, result):
    result.update(complete=True,phase='complete')
    try:
        save(path,result)
        write_packet(output,{'schema':1,'kind':'complete','frames':result.get('frames',320),'full_decode':True,'stereo':True})
    except Exception:
        result['complete']=False
        save(path,result,failure=True)
        raise


def video_packet_timing(index, ticks, mode='diagnostic'):
    from browser_room_transport import qualification_limits, frame_duration_us
    maximum=qualification_limits(mode)['frames']
    require(type(index) is int and 0<=index<maximum,'finite video sequence required')
    require(type(ticks) is int and ticks>0,'positive demuxed video duration required')
    fps=1000000//frame_duration_us(mode)
    return index*ticks,Fraction(1,fps*ticks)


def audio_timeline(packets, seconds):
    require(packets and 0<seconds<=16,'finite audio timeline required')
    require(sum(p.size for p in packets)<=4*1024*1024,'original audio packet-copy guard')
    require(all(p.pts is not None and p.dts is not None and p.time_base>0
                and type(p.duration) is int and p.duration>0 for p in packets),
            'original AAC timestamps and durations required')
    begin=min(p.dts*p.time_base for p in packets)
    span=max((p.dts+p.duration)*p.time_base for p in packets)-begin
    require(1<=span<=120,'original accepted audio-loop bound')
    require(span>=seconds,'prepared audio timeline is shorter than video')
    return [(p.dts*p.time_base-begin,
             int((p.pts*p.time_base-begin)/p.time_base),
             int((p.dts*p.time_base-begin)/p.time_base),p)
            for p in packets if p.dts*p.time_base-begin<seconds]


def decoded_video_time(frame, index, mode='diagnostic'):
    from browser_room_transport import frame_duration_us
    require(frame.width==1920 and frame.height==1080 and frame.pts is not None,
            'decoded video dimensions/PTS changed')
    when=frame.pts*frame.time_base
    fps=1000000//frame_duration_us(mode)
    require(when==Fraction(index,fps),'decoded video is not exact profile cadence')
    return when


def resource_usage(group):
    def integer(name):
        path=group/name
        return int(path.read_text().strip()) if path.exists() else None
    def counters(name):
        return {key:int(value) for key,value in (line.split() for line in (group/name).read_text().splitlines())}
    return {'memory_peak_bytes':integer('memory.peak'),'swap_peak_bytes':integer('memory.swap.peak'),
            'memory_events':counters('memory.events'),'cpu_stat':counters('cpu.stat')}


def measured_levels(path, frames=320):
    import av
    levels=[[0.,0.] for _ in range(frames)]
    with av.open(str(path)) as media:
        audio=media.streams.audio[0];audio.codec_context.thread_count=1
        for frame in media.decode(audio):
            require(frame.layout.name=='stereo' and frame.format.name=='fltp' and frame.pts is not None,'measured stereo timeline required')
            position=round(frame.pts*frame.time_base*frame.sample_rate)
            for channel in range(2):
                values=array.array('f');values.frombytes(bytes(frame.planes[channel])[:frame.samples*4])
                for offset,value in enumerate(values):
                    bucket=((position+offset)*20)//frame.sample_rate
                    if 0<=bucket<frames:levels[bucket][channel]=max(levels[bucket][channel],abs(value))
    require(any(max(row)>0 for row in levels),'actual measured music missing')
    # Explicit measurement quantisation, not synthetic motion or a pass tolerance.
    # AAC reconstruction can overshoot digital full scale. Display meters
    # saturate at1; this does not change the decoded or transmitted soundtrack.
    return [[round(min(1.,value),6) for value in row] for row in levels]


def copy_stream(output, stream):
    # Existing CT105 uses PyAV11; newer CI PyAV removed add_stream(template=).
    # Both APIs copy codec parameters: never re-encode or guess a codec here.
    modern=getattr(output,'add_stream_from_template',None)
    return modern(stream) if callable(modern) else output.add_stream(template=stream)


def prepare_audio(stage, mode='diagnostic'):
    from browser_room_transport import qualification_limits
    qualification_limits(mode)
    if mode in ('ten-minute-qualification','native-ten-minute-10fps'):
        from browser_qualification_media import prepare_long_audio
        return prepare_long_audio(stage,save,copy_stream,measured_levels)
    import av
    target=stage/'results/audio-timeline.m4a'
    with av.open(str(stage/'accepted.m4a')) as source:
        require(len(source.streams.audio)==1,'one accepted audio stream required')
        stream=source.streams.audio[0];stream.codec_context.thread_count=1
        require(stream.codec_context.name=='aac' and stream.codec_context.channels==2,'accepted stereo AAC required')
        duration=float(stream.duration*stream.time_base)
        packets=[p for p in source.demux(stream) if p.size and p.dts is not None and p.pts is not None]
        timeline=audio_timeline(packets,16)
        with av.open(str(target),'w',format='ipod') as output:
            audio=copy_stream(output,stream)
            for when,pts,dts,original in timeline:
                # PyAV11 packet duration is read-only. Keep the original AAC
                # packet (including duration/side data), changing only its origin.
                packet=original;packet.pts=pts
                packet.dts=dts
                packet.stream=audio;output.mux(packet)
    result={'accepted_audio_sha256':sha((stage/'accepted.m4a').read_bytes()),'duration_seconds':duration,'levels':measured_levels(target)}
    require(len(json.dumps(result,separators=(',',':')).encode())<=16384,'measured audio metadata exceeds existing room guard')
    save(stage/'results/audio.json',result)
    return result


def mux_decode(stage, frames, mode='diagnostic'):
    import av
    from browser_room_transport import qualification_limits, frame_duration_us
    require(type(frames) is int and 0<frames<=qualification_limits(mode)['frames'],'finite frame count required')
    result = {}
    fps=1000000//frame_duration_us(mode)
    seconds = Fraction(frames,fps)
    target=stage/'results/preview.mp4'
    if mode in ('ten-minute-qualification','native-ten-minute-10fps'):
        from browser_qualification_media import mux_long
        mux_long(stage,frames,copy_stream,video_packet_timing,mode=mode)
    else:
        with av.open(str(stage/'results/actual.h264'), format='h264', options={'framerate':'20'}) as video_in, av.open(str(stage/'results/audio-timeline.m4a')) as audio_in:
            require(len(video_in.streams.video)==1 and len(audio_in.streams.audio)==1,'one actual video/audio stream required')
            vi,ai=video_in.streams.video[0],audio_in.streams.audio[0]
            require(vi.codec_context.name=='h264' and vi.codec_context.width==1920 and vi.codec_context.height==1080,'actual1080p AVC required')
            require(ai.codec_context.name=='aac' and ai.codec_context.channels==2,'accepted stereo AAC required')
            vi.codec_context.thread_count=1;ai.codec_context.thread_count=1
            video_packets=[packet for packet in video_in.demux(vi) if packet.size]
            audio_packets=[packet for packet in audio_in.demux(ai) if packet.size and packet.pts is not None and packet.dts is not None]
            require(len(video_packets)==frames and audio_packets,'complete demux required')
            timeline=audio_timeline(audio_packets,seconds)
            with av.open(str(target),'w',format='mp4',options={'movflags':'+faststart'}) as output:
                vo=copy_stream(output,vi);ao=copy_stream(output,ai)
                vo.time_base=Fraction(1,20);schedule=[]
                for index,original in enumerate(video_packets):
                    # Raw AnnexB VUI can advertise1200000fps. The admitted chunks
                    # explicitly carry50ms/frame; express that recorded duration
                    # using the packet's read-only duration ticks, not the VUI rate.
                    timestamp,base=video_packet_timing(index,original.duration)
                    packet=original;packet.pts=packet.dts=timestamp
                    packet.time_base=base;packet.stream=vo
                    schedule.append((Fraction(index,20),0,packet))
                for when,pts,dts,packet in timeline:
                    packet.pts=pts;packet.dts=dts;packet.stream=ao
                    schedule.append((when,1,packet))
                for _,_,packet in sorted(schedule,key=lambda item:(item[0],item[1])):output.mux(packet)
    timestamps=[];first=None
    with av.open(str(target)) as media:
        require(len(media.streams.video)==1 and len(media.streams.audio)==1,'combined streams missing')
        video=media.streams.video[0];video.codec_context.thread_count=1
        for frame in media.decode(video):
            when=decoded_video_time(frame,len(timestamps),mode=mode)
            timestamps.append(when)
            if first is None:first=frame
    require(len(timestamps)==frames,'full video decode incomplete')
    with av.open(str(stage/'results/still.png'),'w',format='image2') as image:
        png=image.add_stream('png',rate=1);png.width=1920;png.height=1080;png.pix_fmt='rgb24';png.codec_context.thread_count=1
        first=first.reformat(format='rgb24');first.pts=0;first.time_base=Fraction(1,1)
        for packet in png.encode(first):image.mux(packet)
        for packet in png.encode():image.mux(packet)
    count=0;samples=0;peaks=[0.,0.];energy=[0.,0.];sample_rate=None;coverage=AudioCoverage()
    with av.open(str(target)) as media:
        audio=media.streams.audio[0];audio.codec_context.thread_count=1
        for frame in media.decode(audio):
            coverage.admit(frame)
            require(frame.layout.name=='stereo' and frame.format.name=='fltp','decoded stereo float audio required')
            require(sys.byteorder=='little','existing target byte order changed')
            sample_rate=frame.sample_rate
            for channel in range(2):
                values=array.array('f');values.frombytes(bytes(frame.planes[channel])[:frame.samples*4])
                require(len(values)==frame.samples,'complete audio plane required')
                peaks[channel]=max(peaks[channel],max(abs(v) for v in values))
                energy[channel]+=sum(v*v for v in values)
            count+=1;samples+=frame.samples
    coverage.finish(Fraction(frames,fps))
    require(count>0 and all(value>0 for value in energy),'both audio channels must contain actual sound')
    require(measured_levels(target,frames*20//fps)==json.loads((stage/'results/audio.json').read_bytes())['levels'],'decoded soundtrack/player measurement mismatch')
    result.update(full_decode=True,decoded_video_frames=frames,width=1920,height=1080,video_fps=fps,
                  decoded_audio_frames=count,decoded_audio_samples=samples,sample_rate=sample_rate,
                  decoded_audio_start_seconds=float(coverage.start),decoded_audio_end_seconds=float(coverage.end),
                  decoded_audio_boundary_tolerance_samples=1024,
                  stereo=True,channel_peak=peaks,channel_rms=[(v/samples)**.5 for v in energy],
                  accepted_audio_sha256=sha((stage/'accepted.m4a').read_bytes()),audio_packet_copy=True)
    for name in ['preview.mp4','still.png','actual.h264']:
        path=stage/'results'/name
        digest=hashlib.sha256()
        with path.open('rb') as source:
            for raw in iter(lambda:source.read(65536),b''):digest.update(raw)
        result[name]={'bytes':path.stat().st_size,'sha256':digest.hexdigest()}
    return result


def peer_phase_seconds(mode, phase):
    from browser_room_transport import qualification_limits
    limits=qualification_limits(mode)
    require(phase in ('startup','active','finish'),'known peer phase required')
    if phase=='startup':return 180 if mode=='diagnostic' else 150
    if mode=='diagnostic':return None
    return limits['active_seconds'] if phase=='active' else 150


def run(stage):
    os.umask(0o077)
    result={'schema':1,'complete':False,'actual_state':True,'live_admission':False,'phase':'closure'}
    observer=None;output=None;deadline=None;trial_started=time.monotonic()
    try:
        require(os.geteuid()!=0 and stage.parent==Path('/var/lib/ambient-room/diagnostics'),'nonroot private diagnostic required')
        validate_stage(stage)
        info=(stage/'closure.json').stat();require(info.st_uid==0 and not info.st_mode&0o022,'protected closure required')
        closure=json.loads((stage/'closure.json').read_bytes())
        require(admitted_grant(closure),'wrong action-bound subject/grant')
        from browser_room_transport import qualification_limits
        mode=closure.get('mode','diagnostic');limits=qualification_limits(mode);result['mode']=mode
        long_profile=mode!='diagnostic'
        parsed_expiry=datetime.datetime.fromisoformat(closure['expires_at'].replace('Z','+00:00'))
        require(parsed_expiry.tzinfo is not None,'timezone-aware signed expiry required')
        expiry=parsed_expiry.timestamp()
        require(time.time()+limits['guest_seconds']+10<expiry,'insufficient grant/teardown window')
        whole_end=min(trial_started+limits['guest_seconds'],time.monotonic()+expiry-time.time()-2)
        deadline=PeerDeadline(expiry,peer_phase_seconds(mode,'startup'));deadline.arm()
        for name,expected in closure['files'].items():
            path=stage/name;info=path.stat()
            require(path.parent==stage and not path.is_symlink() and info.st_uid==0 and not info.st_mode&0o022,'source ownership drift')
            require(sha(path.read_bytes())==expected,'immutable source/audio mismatch')
        require(sha((stage/'accepted.m4a').read_bytes())=='d914dff4eab0b5999af96974152581fbf35e524175a3f43630939cff02a93bef','accepted audio binding')
        group=Path('/sys/fs/cgroup')/next(line.split(':',2)[2].strip().lstrip('/') for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
        quota,period=map(int,(group/'cpu.max').read_text().split())
        require(quota==period and int((group/'memory.max').read_text())==512*1024*1024
                and int((group/'memory.swap.max').read_text())==0 and int((group/'pids.max').read_text())==32,'diagnostic resource guards changed')
        config_path=Path('/opt/ambient-room/tall-lamp.json')
        require(sha(config_path.read_bytes())=='e2249975786a3c4f30878421f1dee30d162941150c9e6d37876600b0e22799d6','original reader config binding')
        config=json.loads(config_path.read_bytes())
        require(set(config)=={'host','username','topic','ca_file'} and config['topic']==TOPICS['lights.tall'],'original exact topic/reader required')
        require(sha(Path(config['ca_file']).read_bytes())=='62e376f17588859bdeb4e90d28790dcf31beb5ef38d7c3a66eddd7d1064f6d51','original CA binding')
        del config['topic']
        save(stage/'results/startup.json',{'phase':'protected-peer-booted','source_sha256':closure['renderer_binding_sha256'],'resource_guards':True})
        print(json.dumps({'phase':'protected-peer-booted'}),flush=True)
        result['phase']='paired-fifo-open'
        with DeadlineFIFO(stage/'out.fifo','w',deadline.remaining) as output,DeadlineFIFO(stage/'in.fifo','r',deadline.remaining) as incoming:
            header,payload=read_packet(incoming);command_header(header,'start');require(not payload,'start required')
            result['phase']='prepare-accepted-audio';audio_metadata=prepare_audio(stage,mode)
            if long_profile:
                from browser_qualification_media import public_audio_metadata
            password=(Path(os.environ['CREDENTIALS_DIRECTORY'])/'mqtt-password').read_text().strip()
            observer=RoomSubscriber(**config,password=password);password=None
            condition=threading.Condition();proof=ReconnectProof()
            def wrap(name,original):
                def callback(*args):
                    with condition:
                        original(*args)
                        proof.note(name,observer_cleared(observer) if name=='disconnect' else False)
                        condition.notify_all()
                return callback
            for name in ['connect','disconnect','message','subscribe']:
                attr='on_'+name;setattr(observer.client,attr,wrap(name,getattr(observer.client,attr)))
            result['phase']='original-reader-first-snapshot';observer.start()
            required_channels=set(TOPICS)-{'cheerlights.color'}
            def required_snapshot_ready():
                return observer.state.connected and required_channels <= {row['channel'] for row in observer.snapshot()['records']}
            with condition:ready=condition.wait_for(required_snapshot_ready,timeout=55)
            require(ready,'original complete fresh snapshot absent')
            first=observer.snapshot();fresh_observation(json.dumps(first,separators=(',',':')).encode(),time.time()*1000)
            connection=observer.client.socket();require(connection is not None,'verified TLS socket absent')
            result['tls_version']=connection.version();result['phase']='original-reader-reconnect'
            with condition:baseline=proof.baseline()
            connection.shutdown(socket.SHUT_RDWR)
            with condition:ready=condition.wait_for(lambda:proof.recovered(baseline,required_snapshot_ready()),timeout=55)
            require(ready,'disconnect/reconnect freshness qualification failed')
            recovered=observer.snapshot();fresh_observation(json.dumps(recovered,separators=(',',':')).encode(),time.time()*1000)
            save(stage/'results/source.json',{'first':first,'recovered':recovered,
                'counts':{'connect':proof.connect,'disconnect':proof.disconnect},'disconnect_cleared':True,
                'forced_baseline':baseline['serial'],'disconnect_generation':proof.disconnected_at,'connect_generation':proof.connected_at})
            result['source_freshness_acceptance']=True;result['disconnect_reconnect_acceptance']=True
            write_packet(output,{'schema':1,'kind':'ready','fresh_channels':len(recovered['records']),
                                 'optional_colour_absent':not any(row['channel']=='cheerlights.color' for row in recovered['records']),
                                 'reconnected':True},json.dumps(public_audio_metadata(audio_metadata,0,mode=mode) if long_profile else audio_metadata,separators=(',',':')).encode())
            result['phase']='paired-real-video'
            receiver=None;rows=[];anchor_wall=time.time();anchor_mono=time.monotonic()
            with (stage/'results/actual.h264').open('xb') as video:
                while True:
                    header,payload=read_packet(incoming)
                    require(time.time()+2<expiry,'grant expired')
                    # The signed diagnostic keeps this conservative cumulative
                    # 1ms refusal, even for normal slew. Re-anchoring/allowing
                    # drift would change clock admission and needs exact approval.
                    require(abs((time.time()-anchor_wall)-(time.monotonic()-anchor_mono))<=.001,'guest clock discontinuity')
                    kind=header.get('kind')
                    if kind=='clock':
                        require(type(header.get('nonce')) is str and 0<len(header['nonce'])<=128,'clock nonce required')
                        command_header(header,'clock',nonce=header['nonce']);require(not payload,'clock framing')
                        write_packet(output,{'schema':1,'kind':'clock','nonce':header['nonce'],'wall_ms':int(time.time()*1000)})
                    elif kind in ['begin','state']:
                        command_header(header,kind);require(not payload,'state request framing')
                        if kind=='begin':
                            require(receiver is None,'single video origin required')
                            result['video_resources_before']=resource_usage(group)
                            origin=time.monotonic()
                            active_seconds=peer_phase_seconds(mode,'active')
                            if active_seconds is not None:deadline.end=min(whole_end,origin+active_seconds)
                            receiver=VideoReceiver(closure['renderer_binding_sha256'],origin,mode=mode)
                        require(receiver is not None,'video origin required')
                        snapshot=observer.snapshot();raw=json.dumps(snapshot,separators=(',',':'),allow_nan=False).encode()
                        key=receiver.remember(raw,time.time()*1000)
                        write_packet(output,{'schema':1,'kind':'state','observation_sha256':key},raw)
                    elif kind in ['video','video_batch']:
                        require(receiver is not None,'video origin required')
                        frames=video_batch(header,payload) if kind=='video_batch' else [(header,payload)]
                        admitted=[]
                        for frame_header,frame_payload in frames:
                            row=receiver.admit(frame_header,frame_payload,now_ms=time.time()*1000,mono=time.monotonic(),connected=observer.state.connected)
                            video.write(frame_payload);rows.append({**frame_header,**row});admitted.append(row)
                        if kind=='video':
                            extra={'audio_levels':public_audio_metadata(audio_metadata,receiver.sequence,mode=mode)['levels']} if long_profile else {}
                            write_packet(output,{'schema':1,'kind':'ack',**admitted[0],**extra})
                        else:
                            snapshot=observer.snapshot();raw=json.dumps(snapshot,separators=(',',':'),allow_nan=False).encode()
                            key=receiver.remember(raw,time.time()*1000)
                            extra={'audio_levels':public_audio_metadata(audio_metadata,receiver.sequence,mode=mode)['levels']} if long_profile else {}
                            write_packet(output,{'schema':1,'kind':'batch_ack','frames':admitted,'observation_sha256':key,**extra},raw)
                    elif kind=='finish':
                        command_header(header,'finish',frames=limits['frames'])
                        require(not payload and receiver is not None,'complete finite finish required')
                        result.update(receiver.finish(limits['frames']))
                        final_seconds=peer_phase_seconds(mode,'finish')
                        if final_seconds is not None:deadline.end=min(whole_end,time.monotonic()+final_seconds)
                        break
                    else:raise ValueError('unsupported paired command')
            close_observer(observer,deadline)
            result['network_thread_stopped']=True;observer=None
            result['video_resources_after']=resource_usage(group)
            save(stage/'results/frames.json',rows);result['max_target_lag_ms']=max(row['lag_ms'] for row in rows)
            result['phase']='actual-mux-full-decode';result['media']=mux_decode(stage,limits['frames'],mode)
            result['whole_trial_resources']=resource_usage(group)
            result['whole_trial_seconds']=time.monotonic()-trial_started
            complete_result(output,stage/'results/result.json',result)
        return 0
    except Exception as error:
        # Failure persistence must not race the repeating workload alarm.
        if deadline is not None:deadline.close()
        result['complete']=False
        result['error_class']=type(error).__name__
        import traceback
        result['error_location']=[{'function':frame.name,'line':frame.lineno}
                                  for frame in traceback.extract_tb(error.__traceback__)[-4:]]
        save(stage/'results/result.json',result,failure=True)
        print(json.dumps({'phase':result['phase'],'complete':False,'error_class':type(error).__name__}),flush=True)
        return 1
    finally:
        try:
            if observer is not None:observer.close()
        finally:
            if deadline is not None:deadline.close()


if __name__=='__main__':
    load_frozen_modules(Path(__file__).resolve().parent)
    from browser_room_transport import VideoReceiver, read_packet, write_packet, fresh_observation, require, sha, video_batch, DeadlineFIFO
    from room_mqtt import RoomSubscriber
    from room_state import TOPICS
    def interrupted(*_):raise TimeoutError('finite diagnostic interrupted')
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    raise SystemExit(run(Path(__file__).resolve().parent))
