#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Compile one diagnostic cube pose using the existing native response format."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zlib

import numpy as np

sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_light_response import compile_response,response_key,response_weights,evaluate_response,FrozenLightResponse
from room_compositor import display_rgb


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main(directory,expected_scene):
    directory=Path(directory)
    if directory.is_symlink():raise ValueError('regular capture directory required')
    raw=(directory/'capture.json').read_bytes();manifest=json.loads(raw)
    if (manifest['kind']!='ambient-room-cube-light-response-capture'
            or manifest['synthetic_fixture'] is not True or manifest['complete'] is not True
            or manifest['scene_sha256']!=expected_scene or manifest['exposure']!=1.05
            or manifest['region']!=dict(x=300,y=420,width=210,height=90,face=5,face_size=1024)
            or len(manifest['records'])!=40):raise ValueError('exact diagnostic cube capture required')
    basis_ids={'base','unknown-base'}|{f'{name}-{i}' for name in ('lamp','unknown-lamp') for i in range(4)}
    basis_ids|={f'{name}-{i}' for name in ('full','half') for i in range(3)}
    basis_ids|={f'cross-{lamp}-{rgb}' for lamp in range(4) for rgb in range(3)}
    held_ids={f'held-{i}' for i in range(8)}|{f'held-unknown-{i}' for i in range(4)}
    samples={};rows={};geometry=None
    stamp='2026-12-10T08:00:00.000Z'
    now=int(datetime.datetime.fromisoformat(stamp.replace('Z','+00:00')).timestamp()*1000)
    for row in manifest['records']:
        name=row['id']
        if (name in rows or name not in basis_ids|held_ids or row['file']!=name+'.rgba16'
                or type(row['basis']) is not bool or row['basis']!=(name in basis_ids)):
            raise ValueError('complete unique response design required')
        response_weights(row['mask'],row['color'])
        snapshot=dict(schema=1,records=[dict(**value,observed_at=stamp,expires_at=now+90000) for value in row['values']])
        pose=next(value['value'] for value in row['values'] if value['channel']=='wardrobe.door')
        key=response_key(snapshot,now,pose if pose in ('open','closed') else None)
        if geometry is None:geometry=key
        elif geometry!=key:raise ValueError('nonlighting context changed')
        powers=('lights.tall','lights.small','lights.soldering','lights.ceiling')
        values={value['channel']:value['value'] for value in row['values']}
        if (any(values[channel]!=('on' if row['mask']&(1<<i) else 'off') for i,channel in enumerate(powers))
                or values['cheerlights.color']!=row['color']):raise ValueError('light setting disagrees with values')
        path=directory/row['file']
        if path.is_symlink() or path.stat().st_size!=90*210*4*2:raise ValueError('regular fixed cube region required')
        payload=path.read_bytes()
        if len(payload)!=row['bytes'] or sha(payload)!=row['sha256']:raise ValueError('capture changed')
        rgba=np.frombuffer(payload,dtype='<f2').reshape(90,210,4)
        if not np.isfinite(rgba).all() or (rgba<0).any() or not np.all(rgba[:,:,3]==1):
            raise ValueError('finite opaque cube region required')
        samples[name]=rgba[:,:,:3].astype(np.float32);rows[name]=row
    if set(rows)!=basis_ids|held_ids:raise ValueError('missing response cases')
    destination=Path(tempfile.mkdtemp(prefix='compiled-',dir=directory))
    response=dict(schema=4,kind='ambient-room-frozen-pose-light-response',synthetic_fixture=True,
        geometry_sha256=geometry,scene_sha256=expected_scene,seconds=manifest['seconds'],width=210,height=90,
        exposure=1.05,codec='zlib',strips=[])
    for y in range(0,90,32):
        height=min(32,90-y)
        coefficients=compile_response({key:value[y:y+height] for key,value in samples.items() if key in basis_ids})
        payload=coefficients.tobytes();compressed=zlib.compress(payload,3);name=f'strip-{y}.zlib'
        if zlib.decompress(compressed)!=payload:raise ValueError('response round-trip failed')
        with (destination/name).open('xb') as out:out.write(compressed)
        response['strips'].append(dict(file=name,sha256=sha(compressed),y=y,height=height,
            raw_bytes=len(payload),compressed_bytes=len(compressed)))
    payload=json.dumps(response).encode()
    with (destination/'response.json').open('xb') as out:out.write(payload)
    # Existing signed sender MemoryMax512MiB is a resource bound, not a claim
    # that this local test qualifies aggregate guest memory or actual encoding.
    loaded=FrozenLightResponse(destination/'response.json',expected_geometry=geometry,expected_scene=expected_scene,
        expected_seconds=manifest['seconds'],expected_size=(210,90),max_asset_bytes=512*1024*1024,allow_fixture=True)
    cases=[]
    for name in sorted(held_ids):
        row=rows[name];weights=response_weights(row['mask'],row['color'])
        predicted=np.empty((90,210,3),np.float32)
        for strip in loaded.strips:
            predicted[strip['y']:strip['y']+strip['height']]=evaluate_response(loaded._decode(strip),weights)
        predicted=predicted.astype(np.float16).astype(np.float32)
        error=np.abs(display_rgb(predicted,1.05).astype(np.int16)-display_rgb(samples[name],1.05).astype(np.int16))
        cases.append(dict(id=name,mask=row['mask'],color=row['color'],max_display_error=int(error.max()),
            pixels_different=int(np.count_nonzero(np.any(error!=0,axis=2))),
            pixels_beyond_one=int(np.count_nonzero(np.any(error>1,axis=2)))))
    result=dict(schema=1,capture_manifest_sha256=sha(raw),response_manifest_sha256=sha(payload),
        scene_sha256=expected_scene,geometry_sha256=geometry,seconds=manifest['seconds'],graphics=manifest['graphics'],
        region=manifest['region'],cases=cases,synthetic_fixture=True,full_cycle_qualified=False,
        status_projection_qualified=False,encoder_started=False,live_acceptance=False)
    with (destination/'qualification.json').open('x') as out:json.dump(result,out,indent=2)
    print(json.dumps(dict(directory=str(destination),cases=cases,full_cycle_qualified=False,encoder_started=False)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path);parser.add_argument('expected_scene')
    args=parser.parse_args();main(args.capture,args.expected_scene)
