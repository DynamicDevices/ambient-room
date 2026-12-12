# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Admit exact offline trial packages. No vendor scripts, sources or services."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ROOT = Path('/opt/ambient-room/renderer-trial-20261211-132543')
MANIFEST_SHA = '2472e62844f046d94d36b0ebacc469ec1870d9e534e1689e5f5fe853baf3609c'
BROWSER_SHA = '24227cd5a9259ebdc5108db394cc5998df5ac3635f84f8838a7464a7b5cddd55'


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def call(args):
    result = subprocess.run(args, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=120, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C',
                          'DEBIAN_FRONTEND': 'noninteractive'})
    if result.returncode:
        (ROOT / 'preparation-failure.log').write_bytes(result.stdout)
        raise subprocess.CalledProcessError(result.returncode, args)
    return result.stdout


def main(finish_payload=False):
    if os.getuid() != 0 or Path(__file__).absolute() != ROOT / 'install_room_browser_trial.py':
        raise ValueError('fixed guest root-only installer')
    if sha(ROOT / 'libraries.json') != MANIFEST_SHA:
        raise ValueError('manifest mismatch')
    manifest = json.loads((ROOT / 'libraries.json').read_text())
    if not finish_payload and sha(Path('/var/lib/dpkg/status')) != manifest['sourceDpkgStatusSha256']:
        raise ValueError('guest package state drift')
    if finish_payload and not (ROOT / 'install-result.log').is_file():
        raise ValueError('no completed library installation to resume')
    if not all(manifest[key] is True for key in ('authenticatedAptMetadata',
            'noRemovalsOrUpgrades', 'noNewServiceDefinitions')):
        raise ValueError('incomplete package admission')
    browser = ROOT / 'brave-browser_1.98.63_amd64.deb'
    if sha(browser) != BROWSER_SHA:
        raise ValueError('browser mismatch')
    archives = []
    for row in manifest['packages']:
        if not re.fullmatch(r'[A-Za-z0-9.+_~:%-]+\.deb', row['file']):
            raise ValueError('invalid archive filename')
        archive = ROOT / 'libraries' / row['file']
        if archive.is_symlink() or sha(archive) != row['sha256']:
            raise ValueError('runtime archive mismatch')
        archives.append(str(archive))
    options = ['-o', 'Dir::Etc::sourcelist=/dev/null', '-o', 'Dir::Etc::sourceparts=-',
               '--no-install-recommends', '--no-install-suggests', '--no-upgrade', '--no-remove']
    if not finish_payload:
        plan = call(['apt-get', '--simulate', *options, 'install', *archives])
        (ROOT / 'install-plan.log').write_bytes(plan)
        if re.search(rb'^Remv |^Inst \S+ \[', plan, re.M):
            raise ValueError('refusing removal or upgrade')
        installed = call(['apt-get', '-y', *options, 'install', *archives])
        (ROOT / 'install-result.log').write_bytes(installed)
    if call(['dpkg', '--audit']).strip():
        raise ValueError('package audit is not clean')
    for row in manifest['packages']:
        actual = call(['dpkg-query', '-W', '--showformat=${Status}\t${Version}\t${Architecture}',
                       row['name']]).decode()
        if actual != 'install ok installed\t' + row['version'] + '\t' + row['architecture']:
            raise ValueError('installed package identity mismatch')
    # Private extraction only: never invoke the browser package's maintainer scripts.
    call(['dpkg-deb', '--threads-max=1', '--extract', str(browser), str(ROOT / 'payload')])
    for parent, directories, files in os.walk(ROOT / 'payload', followlinks=False):
        for name in files + directories:
            path = Path(parent) / name
            info = path.lstat()
            if not stat.S_ISLNK(info.st_mode) and info.st_mode & 0o6000:
                path.chmod(stat.S_IMODE(info.st_mode) & ~0o6000)
    work = ROOT / 'work'
    work.mkdir(mode=0o700)
    os.chown(work, 999, 999)
    ROOT.chmod(0o755)
    print(json.dumps({'admitted_libraries': len(archives), 'browser': 'private-payload',
                      'vendor_scripts_executed': False, 'policy_changed': False}))


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--finish-payload']):
        raise SystemExit('unsupported trial preparation mode')
    main(sys.argv[1:] == ['--finish-payload'])
