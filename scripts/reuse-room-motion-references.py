#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Reuse exact Rust phase comparisons when an immutable motion prefix grows.

No rendering, capture, runtime admission or complete-cycle success is invented.
Both plans, actual source/checker/native/reference bytes and every reused phase
payload are checked before a new destination is created. Existing proofs remain
untouched. This does not authorize an operation or replace caller grant checks.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'scripts/guest'))
from room_animation_assets import _fields,_json,_read,_sha
from room_motion_lighting import MotionLightResponse

spec=importlib.util.spec_from_file_location('reuse_reference_progress',Path(__file__).with_name('room-motion-reference-progress.py'))
progress=importlib.util.module_from_spec(spec);spec.loader.exec_module(progress)

IMPLEMENTATION={name:REPO/'scripts'/name for name in (
    'check-room-motion-light-runtime.py','room-motion-reference-progress.py','check-room-light-interactions.py')}
IMPLEMENTATION.update({name:REPO/'scripts/guest'/name for name in (
    'room_animation_assets.py','room_compositor.py','room_light_response.py',
    'room_light_incremental.py','room_motion_lighting.py','room_lz4.py','room_state.py',
    'room_native_compositor.py')})


def read_plan(path):
    raw=_read(path,1024*1024);plan=_json(raw)
    _fields(plan,'schema kind motion_manifest_sha256 reference_manifest_sha256 implementation_sha256 phases reference_renderer')
    if (type(plan['schema']) is not int or plan['schema']!=1
            or plan['kind']!='ambient-room-motion-reference-plan'
            or type(plan['phases']) is not list or not 0<len(plan['phases'])<=320
            or type(plan['implementation_sha256']) is not dict
            or set(plan['implementation_sha256'])!=set(IMPLEMENTATION)):
        raise ValueError('exact source-bound Rust reference plan required')
    for index,row in enumerate(plan['phases']):
        _fields(row,'index capture_sha256 case_ids')
        if (type(row['index']) is not int or row['index']!=index
                or type(row['case_ids']) is not list or len(row['case_ids'])!=12
                or any(type(value) is not str or not value for value in row['case_ids'])
                or len(set(row['case_ids']))!=12):
            raise ValueError('contiguous phases with all twelve held-out cases required')
    return raw,plan


def verify_blocks(directory,name,size,blocks):
    if type(name) is not str or Path(name).name!=name:
        raise ValueError('plain source-bound payload filename required')
    with os.fdopen(os.open(directory/name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size!=size:
            raise ValueError('exact regular payload required')
        offset=0
        for block in blocks:
            # The existing loader validates every block's expansion/layout bound.
            if block['offset']!=offset:raise ValueError('contiguous payload required')
            encoded=stream.read(block['compressed_bytes'])
            if len(encoded)!=block['compressed_bytes'] or _sha(encoded)!=block['sha256']:
                raise ValueError('previously qualified payload bytes changed')
            offset+=len(encoded)
        if offset!=size or stream.read(1):raise ValueError('exact payload coverage required')


def reuse_prefix(old_progress,old_motion,new_motion,new_plan_path,reference,source,native,output):
    old_progress,old_motion,new_motion,new_plan_path,reference,source,native,output=map(Path,
        (old_progress,old_motion,new_motion,new_plan_path,reference,source,native,output))
    if output.exists() or output.is_symlink():raise ValueError('new explicit destination required')
    old_raw,old_plan=read_plan(old_progress/'plan.json')
    new_raw,new_plan=read_plan(new_plan_path)
    for key in ('schema','kind','reference_manifest_sha256','implementation_sha256','reference_renderer'):
        if old_plan[key]!=new_plan[key]:raise ValueError('reference/checker/native identity changed')
    for name,path in IMPLEMENTATION.items():
        if _sha(_read(path,1024*1024))!=old_plan['implementation_sha256'][name]:
            raise ValueError('actual checker implementation changed: '+name)
    renderer=old_plan['reference_renderer']
    _fields(renderer,'backend executable native_sha256')
    if (renderer['backend']!='rust' or not native.is_absolute()
            or renderer['executable']!=str(native)
            or _sha(_read(native,256*1024*1024))!=renderer['native_sha256']):
        raise ValueError('actual qualified native executable required')
    manifests=[]
    for path,plan in ((old_motion,old_plan),(new_motion,new_plan)):
        raw=_read(path,1024*1024)
        if _sha(raw)!=plan['motion_manifest_sha256']:raise ValueError('motion manifest changed')
        manifest=_json(raw)
        _fields(manifest,'schema kind synthetic_fixture complete_cycle scene_sha256 geometry_sha256 reference_response_sha256 reference_seconds width height fps period phases')
        if (type(manifest['synthetic_fixture']) is not bool or not manifest['synthetic_fixture']
                or type(manifest['complete_cycle']) is not bool
                or len(manifest['phases'])!=len(plan['phases'])):
            raise ValueError('explicit matching fixture plan required')
        manifests.append(manifest)
    old,new=manifests
    if (old['complete_cycle'] is not False
            or progress.encoded({key:value for key,value in old.items() if key not in ('phases','complete_cycle')})
            !=progress.encoded({key:value for key,value in new.items() if key not in ('phases','complete_cycle')})
            or len(new['phases'])<=len(old['phases'])
            or progress.encoded(old['phases'])!=progress.encoded(new['phases'][:len(old['phases'])])
            or progress.encoded(old_plan['phases'])!=progress.encoded(new_plan['phases'][:len(old_plan['phases'])])):
        raise ValueError('only an exact unchanged source/context/phase prefix may grow')
    if (_sha(_read(source,16*1024*1024))!=new['scene_sha256']
            or _sha(_read(reference,1024*1024))!=new['reference_response_sha256']
            or new['reference_response_sha256']!=new_plan['reference_manifest_sha256']):
        raise ValueError('actual source/reference bytes changed')
    saved=progress.ReferenceProgress(old_progress,old_plan)
    if not saved.completed:raise ValueError('no verified phase comparison to reuse')
    options=dict(expected_manifest_sha256=new_plan['motion_manifest_sha256'],
        expected_scene=new['scene_sha256'],expected_geometry=new['geometry_sha256'],
        expected_size=(new['width'],new['height']),max_asset_bytes=256*1024*1024,
        allow_fixture=True,backend='python')
    # No native child or numerical rerender: this loader validates the manifest,
    # reference metadata and exact phase layouts using the unchanged contract.
    with MotionLightResponse(new_motion,reference,**options) as motion:
        for plane in motion._reference._planes:
            verify_blocks(reference.parent,plane['file'],plane['bytes'],plane['blocks'])
        for index in saved.completed:
            phase=motion._phase(index)
            if phase['source_capture_sha256']!=new_plan['phases'][index]['capture_sha256']:
                raise ValueError('phase/capture provenance changed')
            verify_blocks(new_motion.parent,phase['payload_file'],phase['payload_bytes'],phase['blocks'])
    # All source/byte/comparison validation precedes creating the destination.
    output.mkdir(mode=0o700)
    provenance=dict(schema=1,kind='ambient-room-exact-reference-prefix-reuse',
        old_plan_sha256=_sha(old_raw),new_plan_sha256=_sha(new_raw),
        old_motion_sha256=old_plan['motion_manifest_sha256'],new_motion_sha256=new_plan['motion_manifest_sha256'],
        phase_indices=list(saved.completed),reference_cases=len(saved.comparisons),
        source_verified=True,payloads_verified=True,comparisons_rerun=False,
        complete_cycle_qualified=False,guest_acceptance=False,live_acceptance=False,
        helper_sha256=_sha(_read(Path(__file__),1024*1024)))
    progress.save_exact(output/'reuse-source.json',provenance)
    target=progress.ReferenceProgress(output,new_plan)
    cursor=0
    for index in saved.completed:
        count=len(new_plan['phases'][index]['case_ids'])
        target.commit(index,saved.comparisons[cursor:cursor+count]);cursor+=count
    progress.save_exact(output/'reuse-complete.json',provenance)
    return dict(directory=str(output),reused_phases=len(target.completed),
        reused_reference_cases=len(target.comparisons),remaining_phases=len(new_plan['phases'])-len(target.completed),
        comparisons_rerun=False,complete_cycle_qualified=False,live_acceptance=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('old-progress','old-motion','new-motion','new-plan','reference','source','native','output'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=vars(parser.parse_args());args['new_plan_path']=args.pop('new_plan')
    print(json.dumps(reuse_prefix(**args),sort_keys=True))
