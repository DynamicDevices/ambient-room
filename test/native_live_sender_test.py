# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# CI regression coverage only. No credentials, source observer or networking.
from fractions import Fraction
import importlib.util
import importlib.metadata
import hashlib
import ast
import io
import json
import re
from pathlib import Path
import tempfile
import os
import py_compile
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

SOURCE=Path(__file__).resolve().parents[1]/'native/scene-port-20261219/native-live-sender.py'
spec=importlib.util.spec_from_file_location('native_live_sender',SOURCE)
sender=importlib.util.module_from_spec(spec);spec.loader.exec_module(sender)


class ContractTests(unittest.TestCase):
    def test_header_reason_is_fixed_and_never_exposes_libav_text(self):
        marker='rtmps://invalid/PRIVATE-KEY'
        cases=[(('rtmp','Server error: '+marker),'rtmp-server-error'),
               (('rtmps','Handshake failed: '+marker),'rtmp-handshake-error'),
               (('tls','Certificate verification failed: '+marker),'tls-certificate-error'),
               (('tls','Error in the pull function: '+marker),'tls-transport-error'),
               (('tcp','Failed to resolve hostname '+marker),'dns-resolution-error'),
               (('tcp','Connection timed out '+marker),'connection-timeout'),
               (('tcp','Connection refused '+marker),'connection-refused'),
               (('flv','dimensions not set '+marker),'flv-dimensions-missing'),
               (('flv','Invalid extradata '+marker),'flv-extradata-invalid'),
               ((marker,'Server error: '+marker),'unclassified'),
               (('rtmp',marker),'unclassified')]
        for (component,message),reason in cases:
            original=OSError(5,marker,marker);original.log=(16,component,message)
            wrapped=sender.HeaderPreparationFailure(original,2031)
            wrapped.__cause__=original
            record=sender.safe_failure_record(wrapped)
            self.assertEqual(record['errno'],5)
            self.assertEqual(record['operation'],'rtmps-flv-header-preparation')
            self.assertEqual(record['operation_elapsed_ms'],2031)
            self.assertEqual(record['libav_reason'],reason)
            self.assertEqual(record['cause']['errno'],5)
            self.assertNotIn(marker,json.dumps(record))
            read_fd,write_fd=os.pipe()
            try:
                sender.emit_failure_record(write_fd,wrapped)
                wire=os.read(read_fd,4096)
            finally:os.close(read_fd);os.close(write_fd)
            self.assertEqual(json.loads(wire),record)
            self.assertNotIn(marker.encode(),wire)

    def test_missing_or_malformed_libav_evidence_stays_unknown(self):
        marker='PRIVATE-KEY'
        for log in (None,(),(16,'tcp'),(16,'tcp',object()),(True,'tcp','Connection refused'),
                    [16,'rtmp','Server error: '+marker]):
            error=OSError(5,marker);error.log=log
            self.assertEqual(sender.fixed_libav_reason(error),'unavailable')
        for log in ((16,'x'*129,'Server error: '+marker),(16,'tcp','Connection refused'+'x'*4097)):
            error=OSError(5,marker);error.log=log
            self.assertEqual(sender.fixed_libav_reason(error),'unclassified')
        class BadLog(OSError):
            @property
            def log(self):raise ValueError(marker)
        self.assertEqual(sender.fixed_libav_reason(BadLog(5,marker)),'unavailable')

    def test_systemd_query_requests_every_property_used_by_authorisation(self):
        tree=ast.parse(SOURCE.read_text())
        authorise=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='authorise')
        query=next(n.value for n in ast.walk(authorise) if isinstance(n,ast.Assign)
                   and any(isinstance(t,ast.Name) and t.id=='keys' for t in n.targets))
        used={n.slice.value for n in ast.walk(authorise) if isinstance(n,ast.Subscript)
              and isinstance(n.value,ast.Name) and n.value.id=='actual'
              and isinstance(n.slice,ast.Constant) and isinstance(n.slice.value,str)}
        expected={'ActiveState','SubState','MemoryMax','MemorySwapMax','TasksMax',
                  'CPUQuotaPerSecUSec','KillMode','Restart','LimitCORE','RestrictAddressFamilies'}
        requested=eval(compile(ast.Expression(query),'unit-query','eval'),{'unit':{'properties':dict.fromkeys(expected)}})
        self.assertIn('ControlGroup',requested)
        self.assertLessEqual(used,requested)

    def test_source_hash_loop_cannot_overwrite_verified_proposal_digest(self):
        tree=ast.parse(SOURCE.read_text())
        authorise=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='authorise')
        loop=next(n for n in authorise.body if isinstance(n,ast.For)
                  and isinstance(n.iter,ast.Call) and ast.unparse(n.iter)=="config['sources'].items()")
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bound';path.write_bytes(b'bound source')
            original='a'*64
            scope={'config':{'sources':{str(path):hashlib.sha256(path.read_bytes()).hexdigest()}},
                   'hashlib':hashlib,'Path':Path,'digest':original}
            exec(compile(ast.Module(body=[loop],type_ignores=[]),'source-loop','exec'),scope)
            self.assertEqual(scope['digest'],original)

    def test_cpu_allowance_is_exact_and_shared(self):
        self.assertEqual(sender.unit_cpu_contract({'properties':{'CPUQuotaPerSecUSec':'1s'}}),100)
        for percent in (100,200):
            self.assertEqual(sender.unit_cpu_contract({'cpu_quota_percent':percent,
                             'properties':{'CPUQuotaPerSecUSec':str(percent//100)+'s'}}),percent)
            sender.require_cpu_max(str(percent*1000)+' 100000',percent)
            for value in ('max 100000','100000 0','0 100000','300000 100000','100000',
                          '100000 100000 extra',str((300-percent)*1000)+' 100000'):
                with self.subTest(percent=percent,value=value),self.assertRaises(AssertionError):
                    sender.require_cpu_max(value,percent)
        for percent in (None,True,'200',0,150,300):
            with self.subTest(percent=percent),self.assertRaises(AssertionError):
                sender.unit_cpu_contract({'cpu_quota_percent':percent,'properties':{'CPUQuotaPerSecUSec':'2s'}})
        with self.assertRaises(AssertionError):
            sender.unit_cpu_contract({'properties':{'CPUQuotaPerSecUSec':'2s'}})
        with self.assertRaises(AssertionError):
            sender.unit_cpu_contract({'cpu_quota_percent':200,'properties':{'CPUQuotaPerSecUSec':'1s'}})

    def test_refusal_exposes_only_fixed_fields_and_bound_source_line(self):
        marker='rtmps://invalid/PRIVATE-KEY'
        code=compile('raise RuntimeError('+repr(marker)+')',str(SOURCE),'exec')
        try:
            exec(code,{})
        except RuntimeError as error:
            record=sender.safe_failure_record(error)
        self.assertEqual(record,{'complete':False,'phase':'native-live-sender',
                                 'error':'refused-or-stopped','source_line':1,
                                 'error_kind':'other','errno':None})
        self.assertNotIn(marker,json.dumps(record))
        try:
            raise RuntimeError(marker)
        except RuntimeError as error:
            self.assertIsNone(sender.safe_failure_record(error)['source_line'])

    def test_numeric_failure_details_never_include_credentials_or_class_names(self):
        marker='rtmps://invalid/PRIVATE-KEY'
        secret_class=type('PRIVATE_KEY_CLASS',(OSError,),{})
        for error,kind,number in [(secret_class(32,marker,marker),'os',32),
                                  (TimeoutError(110,marker),'timeout',110),
                                  (AssertionError(marker),'assertion',None),
                                  (MemoryError(marker),'memory',None)]:
            record=sender.safe_failure_record(error)
            self.assertEqual(record['error_kind'],kind)
            self.assertEqual(record['errno'],number)
            self.assertNotIn(marker,json.dumps(record))
            self.assertNotIn('PRIVATE_KEY_CLASS',json.dumps(record))
        for number in [True,'PRIVATE-KEY',2**40]:
            error=OSError();error.errno=number
            self.assertIsNone(sender.safe_failure_record(error)['errno'])

    def test_refusal_reports_only_fixed_bound_module_label_and_deepest_line(self):
        paths=[(SOURCE.parent/'local-media-peer.py','local-admission'),
               (SOURCE.parents[2]/'scripts/guest/browser_room_transport.py','transport'),
               (SOURCE.parents[2]/'scripts/guest/browser-room-peer.py','original-peer'),
               (SOURCE.parents[2]/'scripts/guest/browser_qualification_media.py','media')]
        marker='rtmps://invalid/PRIVATE-KEY'
        for path,label in paths:
            nested=compile('raise AssertionError(marker)',str(path),'exec')
            outer=compile('exec(nested)',str(SOURCE),'exec')
            try:exec(outer,{'nested':nested,'marker':marker})
            except AssertionError as error:
                record=sender.safe_failure_record(error)
            self.assertEqual(record['source_line'],1)
            self.assertEqual(record['failure_site'],{'module':label,'line':1})
            read_fd,write_fd=os.pipe()
            try:
                # Exercise the fixed-prefix output, not just its safe dictionary.
                try:exec(outer,{'nested':nested,'marker':marker})
                except AssertionError as error:sender.emit_failure_record(write_fd,error)
                emitted=json.loads(os.read(read_fd,4096))
            finally:os.close(write_fd);os.close(read_fd)
            self.assertEqual(emitted,record)
            self.assertNotIn(str(path),json.dumps(emitted))
            self.assertNotIn(marker,json.dumps(emitted))

    def test_unlisted_traceback_path_is_not_serialised_or_labelled(self):
        path='/private/PRIVATE-KEY.py'
        try:exec(compile('raise ValueError("PRIVATE-KEY")',path,'exec'),{})
        except ValueError as error:record=sender.safe_failure_record(error)
        self.assertNotIn('failure_site',record)
        self.assertIsNone(record['source_line'])
        self.assertNotIn('PRIVATE-KEY',json.dumps(record))

    def test_mux_refusal_survives_failing_trailer_cleanup_and_audio_still_closes(self):
        writer=object.__new__(sender.LiveWriter)
        writer.output=Mock();writer.audio=Mock()
        cleanup=OSError(32,'rtmps://invalid/PRIVATE-KEY')
        writer.output.close.side_effect=cleanup
        primary=AssertionError('PRIVATE-KEY')
        with patch.object(sender.LiveWriter,'__enter__',return_value=writer):
            try:
                with writer:
                    exec(compile('raise primary',str(SOURCE),'exec'),{'primary':primary})
            except AssertionError as caught:
                self.assertIs(caught,primary)
                record=sender.safe_failure_record(caught)
            else:self.fail('primary refusal was suppressed')
        self.assertIs(primary.__cause__,cleanup)
        writer.output.close.assert_called_once();writer.audio.close.assert_called_once()
        self.assertEqual(record['source_line'],1)
        self.assertEqual(record['error_kind'],'assertion')
        self.assertEqual(record['cause']['errno'],32)
        self.assertNotIn('PRIVATE-KEY',json.dumps(record))

    def test_close_only_refusal_is_not_suppressed(self):
        writer=object.__new__(sender.LiveWriter)
        writer.output=Mock();writer.audio=Mock()
        cleanup=OSError(32,'PRIVATE-KEY');writer.output.close.side_effect=cleanup
        with patch.object(sender.LiveWriter,'__enter__',return_value=writer):
            with self.assertRaises(OSError) as caught:
                with writer:pass
        self.assertIs(caught.exception,cleanup)
        writer.audio.close.assert_called_once()

    def test_enter_refusal_survives_failing_audio_cleanup(self):
        primary=AssertionError('rtmps://invalid/PRIVATE-KEY')
        cleanup=OSError(32,'rtmps://invalid/PRIVATE-KEY')
        class Streams:
            @property
            def audio(self):raise primary
        audio=SimpleNamespace(streams=Streams(),close=Mock(side_effect=cleanup))
        writer=object.__new__(sender.LiveWriter)
        writer.config={'media_stage':'/unused-ci-fixture'}
        writer.audio=None
        writer.av=SimpleNamespace(open=Mock(return_value=audio))
        try:
            writer.__enter__()
        except AssertionError as caught:
            self.assertIs(caught,primary)
            self.assertIs(caught.__cause__,cleanup)
            record=sender.safe_failure_record(caught)
        else:self.fail('startup refusal was suppressed')
        audio.close.assert_called_once()
        self.assertEqual(record['error_kind'],'assertion')
        self.assertEqual(record['cause']['error_kind'],'os')
        self.assertEqual(record['cause']['errno'],32)
        self.assertNotIn('PRIVATE-KEY',json.dumps(record))
        self.assertEqual(set(record),{'complete','phase','error','source_line','error_kind','errno','cause'})

    def test_emitted_json_keeps_fixed_prefix_and_only_safe_details(self):
        marker='rtmps://invalid/PRIVATE-KEY'
        read_fd,write_fd=os.pipe()
        try:
            sender.emit_failure_record(write_fd,OSError(32,marker,marker))
            raw=os.read(read_fd,4096)
        finally:
            os.close(write_fd);os.close(read_fd)
        self.assertTrue(raw.startswith(b'{"complete":false,"phase":"native-live-sender","error":"refused-or-stopped",'))
        self.assertTrue(raw.endswith(b'\n'))
        record=json.loads(raw)
        self.assertEqual(record,{'complete':False,'phase':'native-live-sender',
                                'error':'refused-or-stopped','source_line':None,
                                'error_kind':'os','errno':32})
        self.assertNotIn(marker.encode(),raw)

    def test_address_family_order_does_not_change_exact_unit_permissions(self):
        expected={'RestrictAddressFamilies':'AF_UNIX AF_INET AF_INET6','MemoryMax':'536870912'}
        sender.require_unit_properties({'RestrictAddressFamilies':'AF_INET AF_INET6 AF_UNIX','MemoryMax':'536870912'},expected)
        for families in ['AF_UNIX','AF_INET AF_UNIX','AF_INET AF_INET6 AF_UNIX AF_PACKET','',None]:
            with self.subTest(families=families),self.assertRaises(AssertionError):
                sender.require_unit_properties({'RestrictAddressFamilies':families,'MemoryMax':'536870912'},expected)
        with self.assertRaises(AssertionError):
            sender.require_unit_properties({'RestrictAddressFamilies':'AF_INET AF_INET6 AF_UNIX','MemoryMax':'1073741824'},expected)

    def test_native_stderr_is_discarded_but_fixed_failure_record_survives(self):
        tree=ast.parse(SOURCE.read_text())
        helper=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='quiet_native_stderr')
        code='import os\n'+ast.unparse(helper)+"\nfd=quiet_native_stderr()\nos.write(2,b'rtmps://invalid/PRIVATE-KEY')\nos.write(fd,b'fixed-refusal\\n')\nos.close(fd)\n"
        result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=5)
        self.assertEqual(result.returncode,0);self.assertEqual(result.stderr,b'fixed-refusal\n')
        self.assertNotIn(b'PRIVATE-KEY',result.stdout+result.stderr)

    def test_existing_timestamp_valid_pyc_cannot_replace_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bound.py';path.write_text("VALUE='CACHE'\n")
            with patch.object(sys,'pycache_prefix',None):py_compile.compile(str(path),doraise=True)
            info=path.stat()
            path.write_text("VALUE='BOUND'\n") # Same byte length and timestamp: cache would be admitted.
            os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
            code="import sys;sys.path.insert(0,sys.argv[1]);import bound;print(bound.VALUE)"
            result=subprocess.run([sys.executable,'-B','-X','pycache_prefix=/proc/ambient-room-no-bytecode','-c',code,directory],capture_output=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(result.stdout.strip(),b'BOUND')

    def test_source_unit_runtime_consumes_staging_and_reserves_shutdown(self):
        tree=ast.parse(SOURCE.with_name('stage-native-scene-peer.py').read_text())
        guest=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUEST' for t in n.targets))
        helper=next(n for n in ast.parse(guest).body if isinstance(n,ast.FunctionDef) and n.name=='source_runtime')
        scope={'math':__import__('math')};exec(compile(ast.Module(body=[helper],type_ignores=[]),'source-runtime','exec'),scope)
        runtime=scope['source_runtime'];initial=runtime(1600,1000)
        self.assertEqual(initial,588);later=runtime(1600,1020,initial)
        self.assertEqual(later,568);self.assertLessEqual(1020+later+10,1598)
        self.assertLessEqual(runtime(1600,1010,later),later) # Never reset the earlier budget.
        with self.assertRaises(AssertionError):runtime(1600,1590)

    def test_ca_requires_signed_hash_and_identical_source_closure(self):
        path=sender.CA_FILE;digest='a'*64
        sender.require_signed_ca({'ca_file':{'path':path,'sha256':digest}},{path:digest})
        for ca,sources in [({'path':path},{}),({'path':path,'sha256':'invalid'},{path:'invalid'}),
                           ({'path':path,'sha256':digest},{}),
                           ({'path':path,'sha256':digest},{path:'b'*64}),
                           ({'path':'/other/ca','sha256':digest},{'/other/ca':digest})]:
            with self.assertRaises((AssertionError,KeyError)):
                sender.require_signed_ca({'ca_file':ca},sources)

    def test_production_deadline_ignores_preparation_and_preserves_unit_origin(self):
        config={'local_deadline_us':'1','expires_at':'2020-01-01T00:00:00Z'}
        with patch.object(sender.time,'time',return_value=1000.),patch.object(sender.time,'monotonic',return_value=2000.):
            sender.production_deadline(config,'2026-12-22T14:00:00Z',1500.,1990.,400.)
        self.assertEqual(config['local_deadline_us'],'2390000000')
        self.assertEqual(config['live_startup_deadline_us'],'2140000000')
        self.assertEqual(config['expires_at'],'2026-12-22T14:00:00Z')
        with patch.object(sender.time,'time',return_value=1201.),patch.object(sender.time,'monotonic',return_value=2201.):
            sender.production_deadline(config,'2026-12-22T14:00:00Z',1500.,1990.,400.)
        self.assertEqual(config['local_deadline_us'],'2390000000')
        self.assertEqual(config['live_startup_deadline_us'],'2140000000')

    def test_startup_alarm_preserves_elapsed_unit_time(self):
        config={'live_startup_deadline_us':'2140000000','local_deadline_us':'2390000000'}
        with patch.object(sender.time,'monotonic_ns',return_value=2100*10**9),patch.object(sender.signal,'setitimer') as arm:
            sender.arm_startup_deadline(config)
            arm.assert_called_once_with(sender.signal.ITIMER_REAL,40.)
        with patch.object(sender.time,'monotonic_ns',return_value=2201*10**9),patch.object(sender.signal,'setitimer') as arm:
            with self.assertRaises(AssertionError):sender.arm_startup_deadline(config)
            arm.assert_not_called()

    def test_first_connection_failure_still_records_attempt_without_secrets(self):
        from contextlib import nullcontext
        with tempfile.TemporaryDirectory() as directory:
            config={'mode':'ten-minute-qualification','output':directory,'_live_proposal_sha256':'a'*64}
            trial={'unit':{'name':'fixture.service'},'destination':{'event_id':'fixture-event'},
                   'credential':{'name':'fixture-key','path':'/fixture-credentials/fixture-key','destination_event_id':'fixture-event'},
                   'ca_file':{'sha256':hashlib.sha256(Path(sender.CA_FILE).read_bytes()).hexdigest()}}
            writer=sender.LiveWriter.__new__(sender.LiveWriter)
            writer.config=config;writer.trial=trial;writer.fps=20;writer.audio=SimpleNamespace(streams=SimpleNamespace(audio=[object()]))
            writer.output=None;writer.startup_ready=False;writer.sequence=0;writer.audio_count=0
            video=SimpleNamespace(streams=SimpleNamespace(video=[SimpleNamespace(codec_context=SimpleNamespace(name='h264',width=1920,height=1080))]))
            def opening(value,*args,**kwargs):
                if isinstance(value,str):
                    self.assertTrue((Path(directory)/'broadcast-attempt.json').is_file())
                    raise OSError('fixture connection failed')
                return nullcontext(video)
            writer.av=SimpleNamespace(open=opening)
            info=SimpleNamespace(st_uid=sender.os.getuid(),st_mode=0o100400)
            with patch.dict(sender.os.environ,{'CREDENTIALS_DIRECTORY':'/fixture-credentials'}),patch.object(sender,'regular_bytes',return_value=(b'fixture-secret-not-a-real-key',info)):
                with self.assertRaises(OSError):writer.begin(b'fixture-idr')
            raw=(Path(directory)/'broadcast-attempt.json').read_text();receipt=json.loads(raw)
            self.assertTrue(receipt['broadcast_attempted'])
            self.assertEqual(receipt['event_id'],'fixture-event')
            self.assertNotIn('fixture-secret',raw);self.assertNotIn('rtmps',raw)
            with self.assertRaises(FileExistsError):sender.record_broadcast_attempt(config,trial)

    def test_systemd_timespans(self):
        self.assertEqual(sender.timespan('9min 50s'),590)
        self.assertEqual(sender.timespan('1s 500ms 20us'),1.50002)
        for value in ('infinity','-1s','1min ignored','NaNs',''):
            with self.assertRaises(AssertionError):sender.timespan(value)

    def test_configuration_must_be_regular(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'data';target.write_bytes(b'123')
            link=Path(directory)/'link';link.symlink_to(target)
            self.assertEqual(sender.regular_bytes(target,3)[0],b'123')
            with self.assertRaises(AssertionError):sender.regular_bytes(target,2)
            with self.assertRaises(OSError):sender.regular_bytes(link,3)

    def test_unsigned_launch_stops_before_credential_access(self):
        with tempfile.TemporaryDirectory() as directory:
            proposal=Path(directory)/'proposal.json';proposal.write_text('{}')
            config=Path(directory)/'config.json';config.write_text(json.dumps({'live_production':{'proposal':str(proposal)}}))
            with patch.object(sender.subprocess,'run',side_effect=PermissionError('not signed')) as verifier:
                with self.assertRaises(PermissionError):sender.authorise(str(config))
                self.assertEqual(verifier.call_count,1)


class AdmissionAckTests(unittest.TestCase):
    def exercise(self,after_write,admit_error=False,stale_after=False):
        peer_spec=importlib.util.spec_from_file_location('local_media_peer_for_ci',SOURCE.with_name('local-media-peer.py'))
        peer=importlib.util.module_from_spec(peer_spec);peer_spec.loader.exec_module(peer)
        now={'mono':1.,'wall':100.};sent=[];remembered=[]
        writer=SimpleNamespace(write_frame=Mock())
        def write_frame(*_):after_write(now);return 2
        writer.write_frame.side_effect=write_frame
        class Context:
            def __enter__(self):return writer
            def __exit__(self,*_):pass
        class Receiver:
            sequence=0;limits={'frames':12000}
            def remember(self,*_):
                remembered.append(True)
                if stale_after and len(remembered)>1:raise ValueError('expired')
                return 'observation-digest'
            def admit(self,*_,**__):
                if admit_error:raise ValueError('rejected')
                self.sequence+=1
                return {'sequence':0,'pts_us':0,'lag_ms':100.}
        header={'sequence':0,'pts_us':0,'observation_sha256':'observation-digest'}
        packets=iter([({'kind':'begin','origin_us':'1000000'},b''),
                      ({'kind':'local_observation','video':header},b'{}'),
                      ({'kind':'local_video','video':header,'connected':True},b'ab')])
        transport=SimpleNamespace(MAX_ENCODED_BYTES=16*1024*1024,VideoReceiver=lambda *a,**k:Receiver(),read_packet=lambda *_:next(packets),
                                  write_packet=lambda _,header:sent.append(header))
        config={'renderer_binding_sha256':'source','mode':'ten-minute-qualification','local_deadline_us':str(10**30)}
        with patch.object(peer,'check_deadline'),patch.object(peer.signal,'setitimer'), \
             patch.object(peer.time,'time',side_effect=lambda:now['wall']),patch.object(peer.time,'monotonic',side_effect=lambda:now['mono']), \
             self.assertRaises((AssertionError,ValueError)):
            peer.accept(config,SimpleNamespace(),transport,Path('/unused'),writer_factory=Context)
        self.assertNotIn('local_ack',[p['kind'] for p in sent])
        return writer,len(remembered)

    def test_original_receiver_refusal_never_calls_live_writer(self):
        writer,_=self.exercise(lambda _:None,admit_error=True)
        writer.write_frame.assert_not_called()

    def test_network_delay_is_checked_before_ack(self):
        def delayed(now):now['mono']+=2.2;now['wall']+=2.2
        writer,_=self.exercise(delayed)
        writer.write_frame.assert_called_once()

    def test_clock_slew_after_mux_is_not_acked(self):
        def slew(now):now['wall']+=.01
        self.exercise(slew)

    def test_source_is_rechecked_after_network_write(self):
        _,count=self.exercise(lambda _:None,stale_after=True)
        self.assertEqual(count,2)


try:
    import av
except ImportError:
    av=None


@unittest.skipIf(av is None,'PyAV supplied by the existing required CI environment')
class RealMuxTests(unittest.TestCase):
    def test_two_real_access_units_and_stereo_aac_are_packet_copied(self):
        self.exercise_packet_copy(20)

    def test_native10_real_access_units_and_stereo_aac_are_packet_copied(self):
        self.exercise_packet_copy(10)

    def exercise_packet_copy(self,fps):
        # A real codec/mux boundary with an in-memory output. This is not a
        # native-GPU, sustained-source, YouTube or listening acceptance proof.
        real_open=av.open
        codec=av.CodecContext.create('libx264','w')
        codec.width=1920;codec.height=1080;codec.pix_fmt='yuv420p'
        codec.time_base=Fraction(1,fps);codec.framerate=Fraction(fps)
        codec.thread_count=1;codec.options={'preset':'ultrafast','tune':'zerolatency','bf':'0','profile':'baseline'}
        video=[]
        for index in range(2):
            frame=av.VideoFrame(1920,1080,'yuv420p')
            for plane,value in zip(frame.planes,(16,128,128)):plane.update(bytes([value])*plane.buffer_size)
            frame.pts=index
            video.extend(codec.encode(frame))
        video.extend(codec.encode(None))
        self.assertEqual(len(video),2)
        class RetainedBytes(io.BytesIO):
            def close(self):pass
        target=RetainedBytes()
        with tempfile.TemporaryDirectory() as directory:
            stage=Path(directory);(stage/'results').mkdir()
            with real_open(str(stage/'results/audio-timeline.m4a'),'w',format='ipod') as audio:
                stream=audio.add_stream('aac',rate=48000);stream.layout='stereo';stream.codec_context.thread_count=1
                encoded=[]
                for index in range(16 if fps==10 else 8):
                    frame=av.AudioFrame(format='fltp',layout='stereo',samples=1024)
                    frame.sample_rate=48000;frame.time_base=Fraction(1,48000);frame.pts=index*1024
                    for plane in frame.planes:plane.update(bytes(plane.buffer_size))
                    encoded.extend(stream.encode(frame))
                encoded.extend(stream.encode(None))
                # The production prepared timeline also starts at zero; keep
                # priming separate from this mux boundary fixture.
                for packet in encoded:
                    packet.pts+=1024;packet.dts+=1024;audio.mux(packet)
            outputs=[]
            def controlled_open(value,*args,**kwargs):
                if kwargs.get('format')=='h264':self.assertEqual(kwargs['options']['framerate'],str(fps))
                if isinstance(value,str) and value.startswith('rtmps://'):
                    self.assertEqual(kwargs['options']['tls_verify'],'1')
                    self.assertEqual(kwargs['options']['ca_file'],sender.CA_FILE)
                    outputs.append(value)
                    return real_open(target,'w',format='flv',options={'flush_packets':'1'})
                return real_open(value,*args,**kwargs)
            original=SimpleNamespace(copy_stream=lambda output,stream:output.add_stream_from_template(stream))
            distribution=importlib.metadata.distribution('av')
            sources={str(Path(distribution.locate_file(p)).resolve()):hashlib.sha256(Path(distribution.locate_file(p)).read_bytes()).hexdigest()
                     for p in distribution.files if Path(distribution.locate_file(p)).is_file()}
            config={'mode':'native-ten-minute-10fps' if fps==10 else 'ten-minute-qualification','output':str(stage),'_live_proposal_sha256':'a'*64,'media_stage':str(stage),'sources':sources,'_live_pyav':{'version':'19.1.0','module':{'path':av.__file__}}}
            trial={'unit':{'name':'fixture.service'},'credential':{'path':'/fixture-credentials/fixture-key','name':'fixture-key','destination_event_id':'fixture-event'},'destination':{'event_id':'fixture-event'},'ca_file':{'path':sender.CA_FILE,'sha256':hashlib.sha256(Path(sender.CA_FILE).read_bytes()).hexdigest()}}
            fake_info=SimpleNamespace(st_uid=sender.os.getuid(),st_mode=0o100400)
            guest=str(SOURCE.parents[2]/'scripts/guest')
            with patch.dict(sender.os.environ,{'CREDENTIALS_DIRECTORY':'/fixture-credentials'}),patch.object(sys,'path',[guest,*sys.path]),patch.object(av,'open',side_effect=controlled_open),patch.object(sender,'regular_bytes',return_value=(b'fixture-not-a-stream-key',fake_info)):
                with sender.LiveWriter(config,trial,original) as writer:
                    first_payload=bytes(video[0])
                    if fps==10:
                        # Real SPS/PPS only: prepare must not mux a scene frame.
                        nals=[n for n in re.split(b'\x00\x00\x00?\x01',first_payload) if n]
                        header=b''.join(b'\0\0\0\1'+n for n in nals if n[0]&31 in (7,8))
                        sender.require_startup_header(header)
                        self.assertEqual(sender.startup_dimensions(header),(1920,1080))
                        with self.assertRaises(AssertionError):
                            writer.write_frame({'sequence':0,'pts_us':0,'duration_us':100000,'keyframe':True},first_payload)
                        self.assertEqual(writer.sequence,0);self.assertIsNone(writer.output)
                        writer.prepare(header)
                        self.assertTrue(writer.startup_ready)
                        self.assertEqual((writer.vo.codec_context.width,writer.vo.codec_context.height),(1920,1080))
                        self.assertEqual(writer.vo.codec_context.extradata,header)
                        self.assertEqual((writer.sequence,writer.audio_count),(0,0))
                        with self.assertRaises(AssertionError):writer.prepare(header)
                        first_payload=header+b''.join(b'\0\0\0\1'+n for n in nals if n[0]&31 not in (7,8))
                    for index,packet in enumerate(video):
                        payload=first_payload if index==0 else bytes(packet)
                        frame_us=1000000//fps
                        self.assertEqual(writer.write_frame({'sequence':index,'pts_us':index*frame_us,'duration_us':frame_us,'keyframe':packet.is_keyframe},payload),len(payload))
                    self.assertEqual(writer.sequence,2)
                    with self.assertRaises(AssertionError):writer.write_frame({'sequence':3,'pts_us':150000,'duration_us':50000,'keyframe':False},b'bad')
            self.assertEqual(len(outputs),1)
            with real_open(io.BytesIO(target.getvalue())) as combined:
                self.assertEqual(combined.streams.audio[0].codec_context.channels,2)
                decoded=list(combined.decode(video=0))
                self.assertEqual(len(decoded),2)
                self.assertTrue(all((f.width,f.height)==(1920,1080) for f in decoded))
                self.assertEqual([f.pts*f.time_base for f in decoded],[Fraction(0),Fraction(1,fps)])


if __name__=='__main__':unittest.main()
