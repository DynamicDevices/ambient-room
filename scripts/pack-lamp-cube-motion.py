#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Pack qualified cube responses into the existing sparse native motion format.

Default requires all320poses. Explicit selected indices are diagnostic fixtures,
never a complete-cycle claim. No source capture or encoder is started here.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT=Path(__file__).parents[1]
ASSETS=ROOT/'artifacts/full-room-production'
sys.path.insert(0,str(ROOT/'scripts/guest'))
from room_light_response import FrozenLightResponse
from room_light_incremental import IncrementalLightResponse
from room_motion_lighting import MotionLightResponse

SPEC=importlib.util.spec_from_file_location('motion_diagnostic',Path(__file__).with_name('check-room-motion-light-response.py'))
MOTION=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(MOTION)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def phase_plan(catalog,indices=None):
    rows={row['index']:row for row in catalog['phases']}
    if len(rows)!=len(catalog['phases']):raise ValueError('unique phase receipts required')
    if indices is None:
        if catalog['complete'] is not True or set(rows)!=set(range(320)):
            raise ValueError('full320pose receipt required by default')
        indices=list(range(320))
    if (not indices or any(type(index) is not int or index not in rows or not 0<=index<320 for index in indices)
            or indices!=sorted(set(indices))):raise ValueError('exact increasing captured phases required')
    return indices,rows


def asset(name):
    path=(ASSETS/name).resolve()
    if not path.is_relative_to(ASSETS.resolve()) or path.is_symlink() or not path.is_file():
        raise ValueError('regular project asset required')
    return path


def recovered_phases(saved,result,indices):
    expected=dict(result,kind='ambient-room-sparse-motion-light-response',phases=saved['phases'])
    if saved!=expected or [row['index'] for row in saved['phases']]!=indices:
        raise ValueError('only exact failed-kind candidate can be recovered')
    return saved['phases']


def main(cycle,incremental_path,indices=None,recover=None):
    catalog_raw=Path(cycle).read_bytes();catalog=json.loads(catalog_raw)
    if (catalog['kind']!='ambient-room-cube-light-cycle' or catalog['synthetic_fixture'] is not True
            or catalog['region']!=dict(x=300,y=420,width=210,height=90,face=5,face_size=1024)
            or (catalog['fps'],catalog['period'])!=(20,16)
            or sha((ROOT/'public/room3d.bundle.js').read_bytes())!=catalog['scene_sha256']):
        raise ValueError('exact current cube cycle required')
    indices,rows=phase_plan(catalog,indices)
    anchor=rows[25];scene=catalog['scene_sha256']
    anchor_raw=asset(anchor['response']).read_bytes()
    if sha(anchor_raw)!=anchor['response_sha256']:raise ValueError('anchor changed')
    anchor_manifest=json.loads(anchor_raw);geometry=anchor_manifest['geometry_sha256']
    options=dict(expected_scene=scene,expected_geometry=geometry,expected_size=(210,90),
        max_asset_bytes=512*1024*1024,allow_fixture=True)
    reference=FrozenLightResponse(asset(anchor['response']),expected_seconds=1.25,**options)
    incremental_path=Path(incremental_path);incremental_raw=incremental_path.read_bytes()
    incremental_metadata=json.loads(incremental_raw)
    if incremental_metadata['parent_response_sha256']!=sha(anchor_raw):raise ValueError('incremental parent changed')
    incremental=IncrementalLightResponse(incremental_path,expected_seconds=1.25,**options)
    destination=Path(recover) if recover is not None else Path(tempfile.mkdtemp(prefix='cube-motion-',dir=ASSETS))
    result=dict(schema=6,kind='ambient-room-motion-light-response',synthetic_fixture=True,
        complete_cycle=indices==list(range(320)),scene_sha256=scene,geometry_sha256=geometry,
        reference_response_sha256=sha(incremental_raw),reference_seconds=1.25,
        width=210,height=90,fps=20,period=16,phases=[])
    saved=None
    if recover is not None:
        if destination.is_symlink() or destination.resolve().parent!=ASSETS.resolve():
            raise ValueError('exact local motion directory required')
        saved=json.loads((destination/'motion.json').read_bytes())
        result['phases']=recovered_phases(saved,result,indices)
    frozen={}
    for index in indices:
        descriptor=rows[index]
        raw=asset(descriptor['response']).read_bytes()
        if sha(raw)!=descriptor['response_sha256'] or descriptor['seconds']!=index/20:
            raise ValueError('phase response changed')
        response=FrozenLightResponse(asset(descriptor['response']),expected_seconds=index/20,**options)
        frozen[index]=response
        if [(row['y'],row['height']) for row in response.strips]!=[(0,32),(32,32),(64,26)]:
            raise ValueError('motion-compatible32row strips required')
        if saved is not None:
            continue  # Native loader validates saved metadata/payloads below.
        phase=dict(schema=1,kind='ambient-room-motion-light-phase',index=index,seconds=index/20,
            source_capture_sha256=descriptor['capture_sha256'],payload_file=f'phase-{index}.lz4',
            payload_bytes=0,blocks=[])
        with (destination/phase['payload_file']).open('xb') as stream:
            for before_row,after_row in zip(reference.strips,response.strips):
                before=reference._decode(before_row);after=response._decode(after_row)
                def emit(block,encoded):
                    block.update(band=after_row['y'],y=after_row['y']+block['y'],offset=stream.tell())
                    stream.write(encoded);phase['blocks'].append(block)
                restored,_=MOTION.roundtrip_strip(before,after,emit=emit)
                if not np.array_equal(restored,after):raise ValueError('cube coefficients changed in motion pack')
            phase['payload_bytes']=stream.tell()
        payload=json.dumps(phase,separators=(',',':')).encode();name=f'phase-{index}.json'
        with (destination/name).open('xb') as out:out.write(payload)
        result['phases'].append(dict(index=index,seconds=index/20,file=name,bytes=len(payload),sha256=sha(payload)))
        if index==indices[0]:
            print(json.dumps(dict(phase='motion-first-phase-packed',index=index)),flush=True)
    payload=json.dumps(result).encode()
    manifest_path=destination/('motion-recovered.json' if saved is not None else 'motion.json')
    with manifest_path.open('xb') as out:out.write(payload)
    motion=MotionLightResponse(manifest_path,incremental_path,
        expected_manifest_sha256=sha(payload),backend='python',**options)
    cases=[]
    for index in indices:
        if motion._phase(index)['source_capture_sha256']!=rows[index]['capture_sha256']:
            raise ValueError('motion phase capture provenance changed')
        descriptor=rows[index];qraw=asset(descriptor['qualification']).read_bytes()
        if sha(qraw)!=descriptor['qualification_sha256']:raise ValueError('held-out proof changed')
        qualification=json.loads(qraw)
        for case in qualification['cases']:
            actual=frozen[index].render(case['mask'],case['color'])
            rendered=motion.render(case['mask'],case['color'],index)
            error=np.abs(actual.astype(np.int16)-rendered.astype(np.int16))
            cases.append(dict(index=index,id=case['id'],max_display_error=int(error.max()),
                pixels_beyond_one=int(np.count_nonzero(np.any(error>1,axis=2)))))
    proof=dict(schema=1,cycle_catalog_sha256=sha(catalog_raw),motion_manifest_sha256=sha(payload),cases=cases,
        complete_cycle=result['complete_cycle'],within_one=all(row['max_display_error']<=1 for row in cases),
        status_projection_qualified=False,encoder_started=False,live_acceptance=False)
    with (destination/'qualification.json').open('x') as out:json.dump(proof,out,indent=2)
    if not proof['within_one']:
        raise ValueError('native motion comparison failed; qualification receipt retained')
    print(json.dumps(dict(directory=str(destination),phases=len(indices),complete_cycle=result['complete_cycle'],
        within_one=proof['within_one'],cases=len(cases),encoder_started=False)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cycle',type=Path);parser.add_argument('reference',type=Path)
    parser.add_argument('--indices',type=int,nargs='+')
    parser.add_argument('--recover',type=Path,help='Reuse exact saved failed-kind candidate; preserve original manifest')
    args=parser.parse_args();main(args.cycle,args.reference,args.indices,args.recover)
