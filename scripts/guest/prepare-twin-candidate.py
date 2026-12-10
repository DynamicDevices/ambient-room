#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Verify a finite-test candidate and install just its offline MQTT dependency.

Run only under separately verified target/approval scope. No HA change, firewall
change, credential load, stream switch or service restart is performed here.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path('/opt/ambient-room/twin-candidate-20261209')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if os.getuid() != 0 or len(sys.argv) != 2 or not re.fullmatch('[0-9a-f]{64}', sys.argv[1]):
        raise ValueError('root and exact expected candidate digest required')
    manifest_path = ROOT / 'candidate.json'
    if sha(manifest_path) != sys.argv[1]:
        raise ValueError('candidate digest mismatch')
    manifest = json.loads(manifest_path.read_text())
    if manifest.get('schema') != 1:
        raise ValueError('candidate schema mismatch')
    allowed = {'stream-twin.py', 'lamp_mqtt.py', 'lamp_state.py', 'prepare-twin-candidate.py',
               'test_lamp_mqtt.py', 'test_lamp_state.py', 'assets/manifest.json',
               'assets/lamp-on.png', 'assets/lamp-off.png', 'assets/lamp-unknown.png',
               'assets/lamp-unavailable.png', 'packages/profile.json',
               'packages/python3-paho-mqtt_1.6.1-1_all.deb'}
    if set(manifest['files']) != allowed:
        raise ValueError('unexpected candidate file set')
    for relative, expected in manifest['files'].items():
        path = ROOT / relative
        if path.is_symlink() or not path.is_file() or sha(path) != expected:
            raise ValueError('candidate content mismatch')
    media = Path('/opt/ambient-room/room.mp4')
    if sha(media) != manifest['original_media_sha256']:
        raise ValueError('working soundtrack/media changed')
    profile = json.loads((ROOT / 'packages/profile.json').read_text())
    packages = profile['packages']
    if (profile.get('purpose') != 'ambient-room-mqtt-subscriber-v1'
            or profile.get('existingGuestCt') != 105 or len(packages) != 1
            or packages[0]['name'] != 'python3-paho-mqtt'
            or packages[0]['version'] != '1.6.1-1'):
        raise ValueError('unexpected offline install profile')
    if sha(Path('/var/lib/dpkg/status')) != profile['sourceDpkgStatusSha256']:
        raise ValueError('guest package state drifted since resolution')
    package = ROOT / 'packages' / packages[0]['file']
    if sha(package) != packages[0]['sha256']:
        raise ValueError('package checksum mismatch')
    if subprocess.check_output(['dpkg', '--audit']):
        raise ValueError('existing dpkg inconsistency')
    args = ['apt-get', '-o', 'Acquire::Retries=0', '--no-install-recommends', '--no-remove']
    plan = subprocess.check_output(args + ['--simulate', 'install', str(package)], text=True, timeout=30)
    installs = [line.split()[1] for line in plan.splitlines() if line.startswith('Inst ')]
    if installs != ['python3-paho-mqtt'] or any(line.startswith('Remv ') for line in plan.splitlines()):
        raise ValueError('unexpected package installation plan')
    # Guest default-deny egress already prevents both root and _apt downloads;
    # only a local, authenticated, exact archive is admitted.
    subprocess.run(args + ['-y', 'install', str(package)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    if subprocess.check_output(['dpkg', '--audit']):
        raise ValueError('dpkg inconsistency after install')
    version = subprocess.check_output(['dpkg-query', '-W', '-f=${Version}', 'python3-paho-mqtt'], text=True)
    if version != '1.6.1-1':
        raise ValueError('installed version mismatch')
    print(json.dumps({'candidate_verified': True, 'mqtt_package': version,
                      'stream_service_changed': False, 'ha_changed': False}))


if __name__ == '__main__':
    main()
