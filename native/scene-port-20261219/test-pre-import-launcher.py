# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Mandatory CI fixtures only. Never invoke main or a real grant/source/network.
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('bootstrap_ci',Path(__file__).with_name('pre-import-launcher.py'))
bootstrap=importlib.util.module_from_spec(spec);spec.loader.exec_module(bootstrap)


class BoundaryTests(unittest.TestCase):
    def studio_fixture(self,path):
        credit='h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/'
        def bind(name,body):
            target=path/name;target.write_bytes(body)
            return {'path':str(target),'sha256':hashlib.sha256(body).hexdigest()}
        expected={'event_id':'event123456','channel_id':'UC'+'a'*22,'studio_url':'https://studio.youtube.com/video/event123456/livestreaming','visibility':'unlisted','auto_start':False,'auto_stop':True}
        setup={**expected,'created':True,'description_readback_verified':True}
        setup_binding=bind('setup.json',json.dumps(setup).encode())
        evidence={key:bind(name,b'fixture') for key,name in [('state','studio-preflight-state.txt'),('screenshot','studio-preflight.png')]}
        observed={**expected,'schema':1,'source':'authenticated-studio-browser','observed_at':'2026-12-21T12:00:00Z','channel_association':'signed-setup-and-current-studio','setup_receipt':setup_binding,'description':'GPL-3.0-or-later. Original stereo music. '+credit,'evidence':evidence}
        trial={'destination':expected,'audience_credit':credit,'event_setup':setup_binding,'studio_evidence':evidence,'studio_preflight':bind('studio-preflight.json',json.dumps(observed).encode()),'verification_order':'studio-before-ingest-public-before-go-live','go_live_requires_public_proof':True,'post_ingest_verification':{'intent':str(path/'public-credit-intent.json'),'studio_observation':str(path/'studio-ingest-observed.json'),'receipt':str(path/'public-credit-result.json')},'launcher':{'receipt':str(path/'pre-import-verified.json')},'unit':{'name':'ambient-room-native-live-fixture.service'},'controller':{'sha256':'a'*64}}
        return trial,observed

    def ingest_fixture(self,path):
        trial,studio=self.studio_fixture(path);digest='b'*64;now=time.time()
        preimport={'proposal_sha256':digest,'controller_pid':123,'controller_sha256':trial['controller']['sha256'],'verified_before_imports':True,'studio_preflight_verified':True,'studio_preflight_sha256':trial['studio_preflight']['sha256'],'public_credit_verified':False,'event_id':trial['destination']['event_id'],'channel_id':trial['destination']['channel_id'],'checked_at':now-2}
        state={'ActiveState':'active','SubState':'running','MainPID':'456','InvocationID':'c'*32}
        startup={'proposal_sha256':digest,'controller_pid':123,'validated':True,'first_ack':{'sequence':0,'pts_us':0,'lag_ms':1},'worker':{'unit':trial['unit']['name'],'state':state}}
        evidence={}
        for key,name in [('state','studio-ingest-state.txt'),('screenshot','studio-ingest.png')]:
            p=path/name;p.write_bytes(b'fixture');evidence[key]={'path':str(p),'sha256':hashlib.sha256(b'fixture').hexdigest()}
        import datetime
        observed={'schema':1,'source':'authenticated-studio-browser','ingest_received':True,'observed_at':datetime.datetime.fromtimestamp(now,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),'event_id':trial['destination']['event_id'],'channel_id':trial['destination']['channel_id'],'studio_url':trial['destination']['studio_url'],'worker_invocation':'c'*32,'evidence':evidence}
        for p,value in [(trial['launcher']['receipt'],preimport),(str(path/'live-startup.json'),startup),(trial['post_ingest_verification']['studio_observation'],observed)]:Path(p).write_text(json.dumps(value))
        return trial,{'output':str(path)},digest,preimport,startup,observed,state

    def test_studio_preflight_requires_fresh_bound_identity_settings_and_credit(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);trial,observed=self.studio_fixture(path)
            now=bootstrap.utc(observed['observed_at'])+1
            self.assertIn('description_sha256',bootstrap.verify_studio_preflight(trial,now=now))
            for key,value in [('event_id','wrong'),('channel_id','wrong'),('auto_start',True),('auto_stop',False),('description','no credit'),('observed_at','2026-12-21T11:00:00Z')]:
                changed={**observed,key:value};raw=json.dumps(changed).encode();Path(trial['studio_preflight']['path']).write_bytes(raw);trial['studio_preflight']['sha256']=hashlib.sha256(raw).hexdigest()
                with self.assertRaises(ValueError):bootstrap.verify_studio_preflight(trial,now=now)
            Path(trial['studio_preflight']['path']).write_text('changed')
            with self.assertRaisesRegex(ValueError,'binding'):bootstrap.verify_studio_preflight(trial,now=now)

    def test_post_ingest_requires_first_ack_fresh_studio_and_running_exact_invocation(self):
        with tempfile.TemporaryDirectory() as directory:
            args=self.ingest_fixture(Path(directory));trial,config,digest,preimport,startup,observed,state=args
            self.assertEqual(bootstrap.validate_ingest_observation(trial,digest,preimport,startup,observed,state)['worker_invocation'],'c'*32)
            cases=[(preimport,{**startup,'first_ack':{}},observed,state),(preimport,startup,{**observed,'ingest_received':False},state),(preimport,startup,{**observed,'event_id':'wrong'},state),(preimport,startup,{**observed,'observed_at':'2026-01-01T00:00:00Z'},state),(preimport,startup,observed,{**state,'InvocationID':'d'*32}),(preimport,startup,observed,{**state,'ActiveState':'inactive'})]
            for a,b,c,d in cases:
                with self.assertRaises(ValueError):bootstrap.validate_ingest_observation(trial,digest,a,b,c,d)

    def test_public_read_is_one_use_and_failure_cannot_create_success_proof(self):
        for failure in [False,True]:
            with tempfile.TemporaryDirectory() as directory:
                trial,config,digest,preimport,startup,observed,state=self.ingest_fixture(Path(directory))
                shown=SimpleNamespace(stdout=('\n'.join(k+'='+v for k,v in state.items())+'\n').encode())
                with patch.object(bootstrap.subprocess,'run',return_value=shown),patch.object(bootstrap,'verify_public_credit',return_value='e'*64,side_effect=ValueError('public event metadata unavailable') if failure else None) as fetch:
                    if failure:
                        with self.assertRaises(ValueError):bootstrap.verify_post_ingest_public(trial,config,digest)
                    else:bootstrap.verify_post_ingest_public(trial,config,digest)
                    receipt=json.loads(Path(trial['post_ingest_verification']['receipt']).read_text());self.assertIs(receipt['verified'],not failure)
                    with self.assertRaises(FileExistsError):bootstrap.verify_post_ingest_public(trial,config,digest)
                    self.assertEqual(fetch.call_count,1)
        with tempfile.TemporaryDirectory() as directory:
            trial,config,digest,*_=self.ingest_fixture(Path(directory))
            with patch.object(bootstrap.os,'pidfd_open',side_effect=ProcessLookupError),patch.object(bootstrap.signal,'pidfd_send_signal') as send:
                with self.assertRaises(ProcessLookupError):bootstrap.request_controller_stop(trial,config,digest)
                send.assert_not_called()

    def test_refusal_reports_safe_reason_and_source_location_without_launch(self):
        output=io.StringIO()
        try:
            bootstrap.credit_from_page('unavailable','event123456','channel','credit')
        except ValueError as error:
            bootstrap.report_refusal(error,{'phase':'public-event-credit'},output)
        result=json.loads(output.getvalue().split(': ',1)[1])
        self.assertEqual(result['phase'],'public-event-credit')
        self.assertEqual(result['error_type'],'ValueError')
        self.assertEqual(result['reason'],'public event description unavailable')
        self.assertEqual(result['location']['function'],'credit_from_page')
        self.assertGreater(result['location']['line'],0)

    def test_refusal_never_prints_untrusted_exception_or_subprocess_output(self):
        secret='fixture-secret-must-not-appear'
        for error in [ValueError(secret),RuntimeError(secret),
                      subprocess.CalledProcessError(1,[secret],output=secret,stderr=secret)]:
            output=io.StringIO()
            bootstrap.report_refusal(error,{'phase':'signature-verification'},output)
            self.assertNotIn(secret,output.getvalue())
            self.assertNotIn('reason',json.loads(output.getvalue().split(': ',1)[1]))

    def test_bootstrap_and_sender_share_hash_bound_shutdown_paths(self):
        path=Path(__file__).with_name('live-shutdown-budget.json')
        config={'shutdown_budget':str(path),'sources':{str(path):hashlib.sha256(path.read_bytes()).hexdigest()}}
        spec=importlib.util.spec_from_file_location('sender_ci',Path(__file__).with_name('native-live-sender.py'))
        sender=importlib.util.module_from_spec(spec);spec.loader.exec_module(sender)
        for module in [bootstrap,sender]:
            self.assertEqual(module.shutdown_reserve(config),149)
            with self.assertRaises((ValueError,AssertionError)):
                module.shutdown_reserve({**config,'sources':{str(path):'0'*64}})

    def test_changed_import_refuses_before_marker_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);module=path/'module.py';marker=path/'ran'
            module.write_text('value=1\n');sources={str(module):hashlib.sha256(module.read_bytes()).hexdigest()}
            bootstrap.verify_closure(sources)
            module.write_text('from pathlib import Path\nPath('+repr(str(marker))+').touch()\n')
            with self.assertRaises(ValueError):
                bootstrap.verify_closure(sources)
                spec=importlib.util.spec_from_file_location('changed',module)
                spec.loader.exec_module(importlib.util.module_from_spec(spec))
            self.assertFalse(marker.exists())

    def test_isolated_no_site_never_processes_hooks_or_pth(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);marker=path/'hook-ran'
            payload='from pathlib import Path;Path('+repr(str(marker))+').touch()\n'
            for name in ['sitecustomize.py','usercustomize.py']: (path/name).write_text(payload)
            (path/'hostile.pth').write_text('import sitecustomize\n');(path/'allowed.py').write_text('value=7\n')
            code="import sys;assert sys.flags.isolated and sys.flags.no_site;sys.path.append(sys.argv[1]);import allowed;assert allowed.value==7;assert 'site' not in sys.modules"
            result=subprocess.run([sys.executable,'-I','-S','-B','-c',code,directory],env={**os.environ,'PYTHONPATH':directory,'PYTHONUSERBASE':directory},cwd=directory,capture_output=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr);self.assertFalse(marker.exists())

    def test_credit_requires_actual_matching_event_and_channel_description(self):
        credit='h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/'
        def page(event='event123456',channel='channel',description=credit):
            return 'var ytInitialPlayerResponse = '+json.dumps({'videoDetails':{'videoId':event,'channelId':channel,'shortDescription':description}})+';'
        self.assertRegex(bootstrap.credit_from_page(page(),'event123456','channel',credit),r'^[a-f0-9]{64}$')
        for value in [page(event='wrong'),page(channel='wrong'),page(description='no credit'),'unavailable']:
            with self.assertRaises(ValueError):bootstrap.credit_from_page(value,'event123456','channel',credit)
        with self.assertRaisesRegex(ValueError,'metadata unavailable'):
            bootstrap.credit_from_page('var ytInitialPlayerResponse = '+json.dumps({'playabilityStatus':{'status':'ERROR','reason':'Video unavailable'}}),'event123456','channel',credit)


if __name__=='__main__':unittest.main()
