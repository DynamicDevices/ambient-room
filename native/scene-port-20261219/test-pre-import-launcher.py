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
import unittest

spec=importlib.util.spec_from_file_location('bootstrap_ci',Path(__file__).with_name('pre-import-launcher.py'))
bootstrap=importlib.util.module_from_spec(spec);spec.loader.exec_module(bootstrap)


class BoundaryTests(unittest.TestCase):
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


if __name__=='__main__':unittest.main()
