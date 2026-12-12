# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import mock_open, patch

spec = importlib.util.spec_from_file_location('policy', Path(__file__).parents[1] /
    'scripts/ambient_userns_policy_trial.py')
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.fail = lambda args: False
        self.states = 'failed\n\ninactive\n'
        def runner(args, timeout=15):
            self.calls.append(args)
            if self.fail(args):
                raise subprocess.CalledProcessError(1, args)
            if args[:2] == ['pct', 'config']:
                return 'unprivileged: 1\ncores: 2\nmemory: 768\nswap: 0\nonboot: 1\n'
            if 'ActiveState' in args:
                return self.states
            if args[-1] == 'ambient-lamp-broker.service':
                return 'active\n'
            return ''
        self.trial = policy.PolicyTrial(runner=runner, now=lambda: 100.)
        self.files = patch.object(self.trial, 'check_files').start()
        patch.object(self.trial, 'enforcing').start()
        patch.object(policy, 'checked_file').start()
        patch.object(Path, 'exists', return_value=False).start()
        patch.object(Path, 'open', mock_open()).start()
        self.addCleanup(patch.stopall)

    def loads(self):
        return [args[-1] for args in self.calls if args[:2] == ['apparmor_parser', '-r']]

    def test_watchdog_is_verified_before_candidate_load(self):
        self.trial.apply()
        arm = next(i for i, args in enumerate(self.calls) if args[0] == 'systemd-run')
        verify = self.calls.index(['systemctl', 'is-active', '--quiet', policy.UNIT + '.timer'])
        load = next(i for i, args in enumerate(self.calls) if args[:2] == ['apparmor_parser', '-r'])
        self.assertLess(arm, verify)
        self.assertLess(verify, load)
        self.assertEqual(self.loads(), [str(policy.CANDIDATE)])

    def test_unarmed_timer_never_loads_candidate_and_restores_original(self):
        self.fail = lambda args: args[:3] == ['systemctl', 'is-active', '--quiet']
        with self.assertRaises(subprocess.CalledProcessError):
            self.trial.apply()
        self.assertEqual(self.loads(), [str(policy.ORIGINAL)])

    def test_candidate_load_failure_restores_original(self):
        self.fail = lambda args: args[:2] == ['apparmor_parser', '-r'] and args[-1] == str(policy.CANDIDATE)
        with self.assertRaises(subprocess.CalledProcessError):
            self.trial.apply()
        self.assertEqual(self.loads(), [str(policy.CANDIDATE), str(policy.ORIGINAL)])

    def test_stop_failures_do_not_skip_restoration(self):
        self.fail = lambda args: 'kill' in args or 'stop' in args
        result = self.trial.rollback()
        self.assertEqual(self.loads(), [str(policy.ORIGINAL)])
        self.assertFalse(result['stop_commands_succeeded'])

    def test_nonempty_cgroup_fails_after_restoring_policy(self):
        self.fail = lambda args: '/bin/sh' in args
        with self.assertRaises(subprocess.CalledProcessError):
            self.trial.rollback()
        self.assertEqual(self.loads(), [str(policy.ORIGINAL)])

    def test_drift_blocks_all_host_operations(self):
        self.files.side_effect = ValueError('drift')
        with self.assertRaises(ValueError):
            self.trial.apply()
        self.assertEqual(self.calls, [])

    def test_running_sender_blocks_policy_change(self):
        self.states = 'active\ninactive\n'
        with self.assertRaises(ValueError):
            self.trial.apply()
        self.assertEqual(self.loads(), [])

    def test_bad_snapshot_uses_only_exact_original_source(self):
        def verify(path, digest=None):
            if path == policy.ORIGINAL:
                raise ValueError('bad snapshot')
        policy.checked_file.side_effect = verify
        self.trial.rollback()
        self.assertEqual(self.loads(), [str(policy.SOURCE)])

    def test_timer_creation_failure_never_loads_candidate(self):
        self.fail = lambda args: args[0] == 'systemd-run'
        with self.assertRaises(subprocess.CalledProcessError):
            self.trial.apply()
        self.assertEqual(self.loads(), [])

    def test_expiry_blocks_lease_not_emergency_rollback(self):
        self.trial.now = lambda: policy.EXPIRY
        with self.assertRaises(ValueError):
            self.trial.apply()
        self.assertEqual(self.calls, [])
        self.assertEqual(self.trial.rollback()['policy'], 'original-restored')


if __name__ == '__main__':
    unittest.main()
