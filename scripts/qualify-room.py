#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Fail-fast offline qualification with content-bound, per-job result reuse.

A plan is local executable configuration, NOT authority. Run inside the existing
authorised finite supervisor. Never point this at a live sender or running pack.
Smoke/targeted successes do not replace exhaustive or final acceptance.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time

STAGES = ('preflight', 'smoke', 'targeted', 'exhaustive', 'final')
PHASES = (0, 1, 79, 80, 159, 160, 239, 240, 318, 319)
TARGETS = {f'phase:{i}' for i in PHASES} | {'lighting-update', 'track-change', 'screen-angle'}


def digest(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'regular dependency/output required: {path}')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)


def validate(plan):
    if set(plan) != {'schema', 'jobs'} or plan['schema'] != 1:
        raise ValueError('schema1 qualification plan required')
    jobs = plan['jobs']
    if not isinstance(jobs, list) or not jobs:
        raise ValueError('nonempty jobs required')
    seen, previous, stages = {}, -1, set()
    coverage = {stage:set() for stage in STAGES}
    for job in jobs:
        required = {'id', 'stage', 'argv', 'cwd', 'inputs', 'needs', 'outputs', 'timeout_seconds', 'env', 'cases'}
        if set(job) != required or not isinstance(job['id'], str) or not job['id'] or job['id'] in seen:
            raise ValueError('unique exact job contract required')
        stage = STAGES.index(job['stage'])
        if stage < previous:
            raise ValueError('preflight → smoke → targeted → exhaustive → final order required')
        previous = stage
        stages.add(job['stage'])
        if not isinstance(job['cases'], list) or not all(isinstance(v, str) for v in job['cases']):
            raise ValueError('explicit case identifiers required')
        coverage[job['stage']].update(job['cases'])
        if (not isinstance(job['argv'], list) or not job['argv']
                or not all(isinstance(v, str) and v for v in job['argv'])
                or not Path(job['argv'][0]).is_absolute()
                or not Path(job['cwd']).is_absolute()):
            raise ValueError('explicit absolute executable/cwd and argv; no shell expansion')
        for field in ('inputs', 'outputs', 'needs'):
            values = job[field]
            if (not isinstance(values, list) or not all(isinstance(v, str) and v for v in values)
                    or (not values and field != 'needs') or len(set(values)) != len(values)):
                raise ValueError(f'explicit unique {field} required')
        if (any(not Path(p).is_absolute() for p in job['inputs'])
                or not isinstance(job['env'], dict)
                or not all(isinstance(k, str) and isinstance(v, str) for k, v in job['env'].items())
                or type(job['timeout_seconds']) is not int or job['timeout_seconds'] <= 0):
            raise ValueError('explicit inputs, environment and finite timeout required')
        for output in job['outputs']:
            path = Path(output)
            if path.is_absolute() or '..' in path.parts or path == Path('.'):
                raise ValueError('outputs must be relative to the new job directory')
        if any(need not in seen for need in job['needs']):
            raise ValueError('needs must name earlier jobs, never forward/cyclic dependencies')
        seen[job['id']] = job
    if stages != set(STAGES):
        raise ValueError('all five qualification stages required; no acceptance shortcut')
    if not TARGETS <= coverage['targeted'] or not {f'phase:{i}' for i in range(320)} <= coverage['exhaustive']:
        raise ValueError('representative boundary/transition cases and all320 final phases required')
    return jobs


def job_key(job, completed):
    # Stage ordering is NOT an invalidation dependency. For example, new player
    # code must pass smoke first but need not invalidate unchanged room pixels.
    # True data dependencies use needs and file-content digests, not HEAD/time.
    inputs = {path: digest(path) for path in job['inputs']}
    executable = Path(job['argv'][0]).resolve(strict=True)
    inputs[job['argv'][0]] = dict(resolved=str(executable),sha256=digest(executable))
    needs = {}
    for name in job['needs']:
        producer = completed[name]
        actual = {output:digest(Path(producer['directory'])/output)
                  for output in producer['outputs']}
        if actual != producer['outputs']:
            raise ValueError('dependency outputs changed during qualification')
        needs[name] = dict(key=producer['key'], outputs=actual)
    return identity(dict(runner=digest(__file__), contract=job, inputs=inputs,
                         needs=needs))


def cached(path, key, outputs):
    try:
        if path.is_symlink() or not path.is_dir():
            return None
        receipt = json.loads((path/'receipt.json').read_text())
        if (not isinstance(receipt, dict) or not isinstance(receipt.get('outputs'), dict)
                or not all(isinstance(name, str) and isinstance(value, str)
                           and len(value) == 64 and all(c in '0123456789abcdef' for c in value)
                           for name, value in receipt['outputs'].items())
                or receipt['key'] != key or receipt['complete'] is not True
                or receipt['directory'] != str(path)
                or set(receipt['outputs']) != set(outputs)
                or any(digest(path/name) != value for name, value in receipt['outputs'].items())):
            return None
        return receipt
    except (OSError, ValueError, KeyError, TypeError):
        return None


def execute(job, directory, seconds):
    # Caller supplies the signed outer deadline/resource envelope. This child
    # additionally owns a finite process group, including on timeout/interruption.
    argv = [arg.replace('{output}', str(directory)) for arg in job['argv']]
    environment = dict(job['env'], AMBIENT_QUALIFICATION_OUTPUT=str(directory))
    with (directory/'stdout.log').open('x') as out, (directory/'stderr.log').open('x') as err:
        child = subprocess.Popen(argv, cwd=job['cwd'], env=environment,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            if child.wait(timeout=seconds) != 0:
                raise RuntimeError(f"qualification job failed: {job['id']}; see {directory}")
        finally:
            # Also remove owned descendants left behind by a successful wrapper.
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
            finally:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def run(plan, root, deadline, *, executor=execute):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError('finite authorised deadline required')
    jobs = validate(plan)
    if not root.is_absolute() or root.is_symlink():
        raise ValueError('absolute owned evidence/cache directory required')
    root.mkdir(parents=True, exist_ok=True)
    completed = {}
    for job in jobs:
        if time.time()+15 >= deadline:
            raise TimeoutError('qualification deadline ended; retain results, no renewal')
        key = job_key(job, completed)
        # A corrupt receipt never turns into a pass or gets overwritten. A new
        # attempt is explicit in the filesystem and preserves original evidence.
        candidates = sorted(root.glob(key+'-*'))
        receipt = next((value for path in candidates
                        if (value := cached(path, key, job['outputs'])) is not None), None)
        reused = receipt is not None
        if receipt is None:
            import tempfile
            directory = Path(tempfile.mkdtemp(prefix=key+'-', dir=root))
            seconds = min(job['timeout_seconds'], deadline-time.time()-15)
            try:
                command = dict(job,argv=list(job['argv']))
                for name in job['needs']:
                    for output in completed[name]['outputs']:
                        token = '{need:'+name+':'+output+'}'
                        value = str(Path(completed[name]['directory'])/output)
                        command['argv'] = [arg.replace(token,value) for arg in command['argv']]
                if any('{need:' in arg for arg in command['argv']):
                    raise ValueError('undeclared dependency output reference')
                executor(command, directory, seconds)
                if time.time()+15 >= deadline or job_key(job, completed) != key:
                    raise ValueError('deadline or inputs changed during qualification')
                receipt = dict(key=key, complete=True, job=job['id'], stage=job['stage'],
                               directory=str(directory), outputs={name:digest(directory/name) for name in job['outputs']})
                write_new(directory/'receipt.json', receipt)
            except BaseException as error:
                write_new(directory/'failure.json', dict(complete=False, job=job['id'],
                          error=type(error).__name__, automatic_retry=False))
                raise
        completed[job['id']] = receipt
        print(json.dumps(dict(job=job['id'], stage=job['stage'], reused=reused,
                              directory=receipt['directory'])), flush=True)
    return completed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--deadline', type=float, required=True, help='authorised Unix deadline, not a renewal')
    args = parser.parse_args()
    def stop(*unused):
        raise InterruptedError('qualification stopped; preserve completed results')
    signal.signal(signal.SIGTERM, stop)
    run(json.loads(args.plan.read_text()), args.cache, args.deadline)


if __name__ == '__main__':
    main()
