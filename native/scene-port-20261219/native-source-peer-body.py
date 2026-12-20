# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Inserted into the original frozen peer helper closure. Source ONLY, no media.
def run(stage):
    import select
    os.umask(0o077)
    observer=None;deadline=None
    result={'complete':False,'source_only':True,'actual_state':True,'media_acceptance':False}
    started=time.monotonic()
    try:
        require(os.geteuid()!=0,'nonroot original observer required');validate_stage(stage)
        closure=json.loads((stage/'closure.json').read_bytes())
        require(admitted_grant(closure),'wrong local-placement grant')
        require(closure.get('role')=='original-source-only','source-only placement required')
        group=Path('/sys/fs/cgroup')/next(line.split(':',2)[2].strip().lstrip('/') for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0:'))
        result['pid']=os.getpid();result['invocation']=os.environ['INVOCATION_ID']
        for name,digest in closure['files'].items():
            path=stage/name;info=path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022 and sha(path.read_bytes())==digest,'source closure drift')
        loader={'__name__':'frozen_paho_loader'}
        exec(compile((stage/'source-paho-loader.py').read_bytes(),str(stage/'source-paho-loader.py'),'exec'),loader)
        loader['install_paho'](json.loads((stage/'paho-manifest.json').read_bytes()))
        expiry=datetime.datetime.fromisoformat(closure['expires_at'].replace('Z','+00:00')).timestamp()
        whole_end=min(started+900,time.monotonic()+expiry-time.time()-2)
        if 'production_cutoff_utc' in closure:
            cutoff=datetime.datetime.fromisoformat(closure['production_cutoff_utc'].replace('Z','+00:00')).timestamp()
            require(time.time()<cutoff<=expiry,'production source cutoff required')
            whole_end=min(whole_end,time.monotonic()+cutoff-time.time()-12)
        deadline=PeerDeadline(expiry,150);deadline.arm()
        deadline.end=min(deadline.end,whole_end);deadline.remaining()
        config_path=Path('/opt/ambient-room/tall-lamp.json')
        require(sha(config_path.read_bytes())=='e2249975786a3c4f30878421f1dee30d162941150c9e6d37876600b0e22799d6','original reader config binding')
        config=json.loads(config_path.read_bytes())
        require(set(config)=={'host','username','topic','ca_file'} and config['topic']==TOPICS['lights.tall'],'original exact reader required')
        require(sha(Path(config['ca_file']).read_bytes())=='62e376f17588859bdeb4e90d28790dcf31beb5ef38d7c3a66eddd7d1064f6d51','original CA binding')
        del config['topic']
        with DeadlineFIFO(stage/'out.fifo','w',deadline.remaining) as output,DeadlineFIFO(stage/'in.fifo','r',deadline.remaining) as incoming:
            header,payload=read_packet(incoming);command_header(header,'start');require(not payload,'start framing')
            password=(Path(os.environ['CREDENTIALS_DIRECTORY'])/'mqtt-password').read_text().strip()
            observer=RoomSubscriber(**config,password=password);password=None
            require(not observer.running,'set scope before connect')
            observer.topics=tuple(topic for channel,topic in TOPICS.items() if channel!='cheerlights.color')
            require(len(observer.topics)==17,'private17 source scope')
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
            required=set(TOPICS)-{'cheerlights.color'}
            def ready():return observer.state.connected and required=={r['channel'] for r in observer.snapshot()['records']}
            observer.start()
            with condition:ok=condition.wait_for(ready,timeout=55)
            require(ok,'original fresh source missing')
            first=observer.snapshot();fresh_observation(json.dumps(first,separators=(',',':')).encode(),time.time()*1000)
            connection=observer.client.socket();require(connection is not None,'TLS socket missing');result['tls_version']=connection.version()
            with condition:baseline=proof.baseline()
            connection.shutdown(socket.SHUT_RDWR)
            with condition:ok=condition.wait_for(lambda:proof.recovered(baseline,ready()),timeout=55)
            require(ok,'original reconnect proof failed')
            recovered=observer.snapshot();fresh_observation(json.dumps(recovered,separators=(',',':')).encode(),time.time()*1000)
            save(stage/'results/source.json',{'first':first,'recovered':recovered,'reconnected':True,'private_channels':17})
            write_packet(output,{'schema':1,'kind':'source_ready','fresh_channels':17,'optional_colour_absent':True,'reconnected':True,'pid':os.getpid(),'invocation':os.environ['INVOCATION_ID']})
            header,payload=read_packet(incoming);nonce=header.get('nonce')
            require(type(nonce) is str and 0<len(nonce)<=128 and not payload,'clock framing')
            command_header(header,'clock',nonce=nonce)
            write_packet(output,{'schema':1,'kind':'clock','nonce':nonce,'wall_ms':int(time.time()*1000)})
            header,payload=read_packet(incoming);command_header(header,'watch');require(not payload,'watch framing')
            deadline.end=whole_end
            anchor_wall=time.time();anchor_mono=time.monotonic();sequence=0
            result.update(source_messages=0,max_write_ms=0,max_emit_gap_ms=0)
            last_emit=time.monotonic()
            while True:
                deadline.remaining()
                require(abs((time.time()-anchor_wall)-(time.monotonic()-anchor_mono))<=.001,'guest clock discontinuity')
                # Original request/reply state route, independent of video.
                # One outstanding request prevents an accumulated stream of old
                # snapshots behind a stalled forwarding connection.
                header,payload=read_packet(incoming)
                require(not payload,'source request framing')
                if header.get('kind')=='finish':command_header(header,'finish');break
                command_header(header,'state')
                require(abs((time.time()-anchor_wall)-(time.monotonic()-anchor_mono))<=.001,'guest clock discontinuity')
                snapshot=observer.snapshot();raw=json.dumps(snapshot,separators=(',',':'),allow_nan=False).encode()
                before=time.monotonic();result['max_emit_gap_ms']=max(result['max_emit_gap_ms'],(before-last_emit)*1000)
                write_packet(output,{'schema':1,'kind':'source_state','sequence':sequence,'observation_sha256':sha(raw),'connected':observer.state.connected},raw);sequence+=1
                after=time.monotonic();result['max_write_ms']=max(result['max_write_ms'],(after-before)*1000);result['source_messages']=sequence;last_emit=before
            close_observer(observer,deadline);observer=None
            result.update(complete=True,network_thread_stopped=True,reconnected=True,source_messages=sequence,connects=proof.connect,disconnects=proof.disconnect,whole_seconds=time.monotonic()-started,resources=resource_usage(group))
            save(stage/'results/result.json',result)
            write_packet(output,{'schema':1,'kind':'source_complete','result':result})
        return 0
    except Exception as error:
        if deadline is not None:deadline.close()
        result.update(error_class=type(error).__name__,error=str(error)[:1000])
        if 'group' in locals():result['resources']=resource_usage(group)
        save(stage/'results/result.json',result,failure=True)
        return 1
    finally:
        try:
            if observer is not None:observer.close()
        finally:
            if deadline is not None:deadline.close()
