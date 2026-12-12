# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Fixed CT105 policy transaction. Root deployment requires separate signed approval."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

ROOT = Path('/run/ambient-room-userns-trial-20261211-135744')
SELF = ROOT / 'policy.py'
ORIGINAL = ROOT / 'original.profile'
CANDIDATE = ROOT / 'candidate.profile'
SOURCE = Path('/var/lib/lxc/105/apparmor/lxc-105_<-var-lib-lxc>')
CONFIG = Path('/etc/pve/lxc/105.conf')
PROFILE = 'lxc-105_</var/lib/lxc>'
ORIGINAL_SHA = '3f74525ff873dfb4959f9a0e62af1ed99ad21d10ccb492d178ab751400d62268'
CANDIDATE_SHA = '0d21ea8239aeca7f2cefa2fef5768855a3f9379ed13e7aef572ff01f6e425454'
CONFIG_SHA = 'bf22fae4af0436413c18849d05889a8fc8360f7e7a55077632242878f662106a'
UNIT = 'ambient-room-userns-rollback-20261211-135744'
TRIAL = 'ambient-room-renderer-feasibility-20261211-132543.service'
EXPIRY = datetime.datetime(2026, 12, 12, 22, 16, 45, tzinfo=datetime.timezone.utc).timestamp()


def run(args, timeout=15):
    result = subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C'})
    return result.stdout.decode('utf-8', errors='strict')


def checked_file(path, digest=None):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError('unsafe trial file')
    if digest and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('trial source drift')


class PolicyTrial:
    def __init__(self, runner=run, now=time.time):
        self.run, self.now = runner, now
        self.phase = 'validation'
        self.failure_phase = None

    def check_files(self):
        info = ROOT.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError('unsafe trial directory')
        checked_file(SELF)
        checked_file(ORIGINAL, ORIGINAL_SHA)
        checked_file(CANDIDATE, CANDIDATE_SHA)
        checked_file(SOURCE, ORIGINAL_SHA)
        checked_file(CONFIG, CONFIG_SHA)

    def enforcing(self):
        profiles = Path('/sys/kernel/security/apparmor/profiles').read_text().splitlines()
        if PROFILE + ' (enforce)' not in profiles:
            raise ValueError('expected enforcing profile absent')

    def stage(self):
        info = ROOT.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError('unsafe trial directory')
        checked_file(SELF)
        checked_file(SOURCE, ORIGINAL_SHA)
        checked_file(CONFIG, CONFIG_SHA)
        original = SOURCE.read_bytes()
        if not original.endswith(b'}\n'):
            raise ValueError('unexpected original profile ending')
        candidate = original[:-2] + b'  userns,\n}\n'
        if hashlib.sha256(candidate).hexdigest() != CANDIDATE_SHA:
            raise ValueError('unexpected candidate bytes')
        for path, data in ((ORIGINAL, original), (CANDIDATE, candidate)):
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o400)
            with os.fdopen(fd, 'wb') as output:
                output.write(data)
        return {'policy_loaded': False, 'original_and_candidate': 'staged'}

    def load(self, path):
        self.run(['apparmor_parser', '-r', '-K', '-b', '/etc/apparmor.d', str(path)])

    def apply(self):
        self.check_files()
        self.enforcing()
        if self.now() + 600 > EXPIRY or (ROOT / 'lease.json').exists():
            raise ValueError('expired or overlapping policy lease')
        values = self.run(['pct', 'config', '105'])
        config = dict(line.split(': ', 1) for line in values.splitlines() if ': ' in line)
        if any(config.get(key) != value for key, value in
               {'unprivileged': '1', 'cores': '2', 'memory': '768', 'swap': '0', 'onboot': '1'}.items()):
            raise ValueError('guest boundary drift')
        states = self.run(['pct', 'exec', '105', '--', 'systemctl', 'show',
                          'ambient-room.service', 'ambient-room-ultra-trial.service',
                          '-p', 'ActiveState', '--value']).splitlines()
        states = [value for value in states if value]
        if len(states) != 2 or any(value not in ('inactive', 'failed') for value in states):
            raise ValueError('sender must remain stopped')
        for path in (ORIGINAL, CANDIDATE):
            self.run(['apparmor_parser', '-Q', '-K', '-b', '/etc/apparmor.d', str(path)])
        self.phase = 'watchdog-arm'
        self.run(['systemd-run', '--unit=' + UNIT, '--on-active=540s',
                  '--timer-property=AccuracySec=1s', '--property=RuntimeMaxSec=55',
                  '--property=UMask=0077', '/usr/bin/python3', str(SELF), 'rollback'])
        # If any operation after timer creation fails, original policy must be
        # restored. Never treat timer creation alone as an armed watchdog.
        try:
            self.run(['systemctl', 'is-active', '--quiet', UNIT + '.timer'])
            with (ROOT / 'lease.json').open('x') as output:
                json.dump({'started_at': self.now(), 'maximum_seconds': 600}, output)
            self.phase = 'candidate-load'
            self.load(CANDIDATE)
            self.enforcing()
        except Exception:
            self.failure_phase = self.phase
            self.rollback()
            raise
        return {'policy': 'temporary-userns', 'rollback_timer': 'armed', 'maximum_seconds': 600}

    def rollback(self):
        # Stop errors must not skip the security restoration. The immutable
        # original source is checked independently of candidate/config drift.
        stopped = True
        self.phase = 'rollback-stop'
        for action in (['kill', '--kill-whom=all', '--signal=KILL', TRIAL], ['stop', TRIAL]):
            try:
                self.run(['pct', 'exec', '105', '--', 'systemctl', *action], timeout=10)
            except Exception:
                stopped = False
        original = ORIGINAL
        try:
            checked_file(original, ORIGINAL_SHA)
        except (OSError, ValueError):
            # The untouched generated source is an independently hashed
            # fallback; never leave permission active just for a bad snapshot.
            original = SOURCE
            checked_file(original, ORIGINAL_SHA)
        self.phase = 'original-load'
        self.load(original)
        self.enforcing()
        self.phase = 'rollback-checks'
        checked_file(SOURCE, ORIGINAL_SHA)
        checked_file(CONFIG, CONFIG_SHA)
        # No surviving children may be claimed merely from a stop return code.
        cgroup = '/sys/fs/cgroup/system.slice/' + TRIAL + '/cgroup.procs'
        self.run(['pct', 'exec', '105', '--', '/bin/sh', '-c',
                  'test ! -e "' + cgroup + '" || ! read -r pid < "' + cgroup + '"'], timeout=5)
        broker = self.run(['pct', 'exec', '105', '--', 'systemctl', 'is-active',
                          'ambient-lamp-broker.service'], timeout=5).strip()
        if broker != 'active':
            raise ValueError('backend status changed')
        result = {'policy': 'original-restored', 'trial_cgroup_empty': True,
                  'stop_commands_succeeded': stopped, 'broker': broker}
        with (ROOT / 'rollback.json').open('w') as output:
            json.dump(result, output)
        return result


if __name__ == '__main__':
    if os.getuid() != 0 or Path(__file__).absolute() != SELF or sys.argv[1:] not in (['stage'], ['apply'], ['rollback']):
        raise SystemExit('fixed root-only policy helper')
    trial = PolicyTrial()
    try:
        print(json.dumps(getattr(trial, sys.argv[1])()))
    except Exception as error:
        failure = {'phase': trial.phase, 'initial_failure_phase': trial.failure_phase,
                   'error_type': type(error).__name__, 'returncode': getattr(error, 'returncode', None)}
        try:
            with (ROOT / 'failure.json').open('w') as output:
                json.dump(failure, output)
        except OSError:
            pass
        # Keep full privileged command details out of the controller transcript.
        raise SystemExit('policy transaction failed; preserve recovery controls and inspect private evidence')
