#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Finite source-bound monitor lighting comparison, not live admission."""
from contextlib import ExitStack
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_canonical_monitor import CanonicalMonitorTextureSampler, NativeDynamicCanonicalMonitor
from room_compositor import display_rgb
from room_light_response import compile_response, response_weights
from room_monitor_projector import MonitorProjector
from room_native_compositor import NativeReferenceBands, DisplayTransform
from room_player_renderer import monitor_context_digest

LIGHTS=('lights.tall','lights.small','lights.soldering','lights.ceiling')
CUBE_BYTES=1024*1024*4*2


def sample_contract():
    rows=[('base',0,'#000000',True)]
    rows += [(f'lamp-{index}',1<<index,'#000000',True) for index in range(4)]
    for rgb,(full,half) in enumerate(zip(('#ff0000','#00ff00','#0000ff'),('#800000','#008000','#000080'))):
        rows += [(f'full-{rgb}',0,full,True),(f'half-{rgb}',0,half,True)]
        rows += [(f'cross-{lamp}-{rgb}',1<<lamp,full,True) for lamp in range(4)]
    rows += [('unknown-base',0,'unknown',True)]
    rows += [(f'unknown-lamp-{index}',1<<index,'unknown',True) for index in range(4)]
    rows += [(f'held-{index}',mask,color,False) for index,(mask,color) in enumerate(zip(
        (0,1,2,4,8,5,10,15),('#ffffff','#83c5ff','#b34cd9','#ffb76b','#44dbac','#808080','#00ff80','#cbaa37')))]
    rows += [(f'held-unknown-{index}',mask,'unknown',False) for index,mask in enumerate((15,5,10,3))]
    return rows


def file_bytes(root,row,size):
    _fields(row,'file bytes sha256')
    if (type(row['file']) is not str or Path(row['file']).name!=row['file']
            or type(row['bytes']) is not int or row['bytes']!=size or not _digest(row['sha256'])):
        raise ValueError('exact local response asset required')
    raw=_read(root/row['file'],size)
    if len(raw)!=size or _sha(raw)!=row['sha256']:raise ValueError('monitor response capture changed')
    return raw


def reference_passed(row):
    return (row.get('native_equals_python') is True
        and all(type(row.get(key)) is int and 0<=row[key]<=1
                for key in ('max_display_error','cube_max_display_error'))
        and all(type(row.get(key)) is int and row[key]==0
                for key in ('channels_over_1','cube_channels_over_1')))


def projection_derivation(root,manifest):
    """Verify the bound sidecar and independently derive its corrected bytes."""
    record=manifest['projection_origin']
    if (type(record) is not dict or record.get('file')!='projection-origin.json'
            or type(record.get('bytes')) is not int or not 0<record['bytes']<=2048):
        raise ValueError('bounded projection derivation record required')
    origin=_json(file_bytes(root,record,record['bytes']))
    _fields(origin,'method original corrected_sha256 scene_sha256 capture_sha256 seconds')
    if (not _digest(origin['scene_sha256']) or not _digest(origin['capture_sha256'])
            or type(origin['seconds']) not in (int,float) or not np.isfinite(origin['seconds'])
            or any(origin[key]!=manifest[key] for key in ('scene_sha256','capture_sha256','seconds'))):
        raise ValueError('projection derivation source or phase changed')
    if (type(origin['original']) is not dict or origin['original'].get('file')!='projection-original.weights32'
            or type(manifest['projection']) is not dict or manifest['projection'].get('file')!='projection.weights32'):
        raise ValueError('exact original and corrected projection files required')
    original=file_bytes(root,origin['original'],48*74*4*4)
    corrected=file_bytes(root,manifest['projection'],48*74*4*4)
    if origin['corrected_sha256']!=_sha(corrected):raise ValueError('corrected projection derivation changed')
    weights=np.frombuffer(original,'<f4').reshape(48,74,4)
    if not np.isfinite(weights).all() or np.any(weights<0) or np.any(weights>1):
        raise ValueError('finite bounded original projection required')
    derived=weights.copy()
    opaque=bool(np.all(weights[:,:,3]==1))
    method='bilinear-partition-of-unity-fourth-weight' if opaque else 'four-measured-channels'
    if opaque:
        total=(weights[:,:,0]+weights[:,:,1])+weights[:,:,2]
        if np.any(total>1):raise ValueError('invalid original RGB partition')
        derived[:,:,3]=np.float32(1)-total
    if (origin['method']!=method or derived.tobytes()!=corrected
            or np.any(abs(derived.sum(axis=2)-1)>4*np.finfo(np.float32).eps)):
        raise ValueError('projection partition derivation does not match its original bytes')
    return corrected


def source_digest(path):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError('regular source file required')
        return hashlib.file_digest(stream,'sha256').hexdigest()


def cube(root,row):
    value=np.frombuffer(file_bytes(root,row,CUBE_BYTES),'<f2').reshape(1024,1024,4)
    if not np.isfinite(value).all() or np.any(value<0):raise ValueError('finite nonnegative cube capture required')
    return value


def packed_planes(samples):
    response=compile_response(samples)
    total=response.shape[2]
    width=min(total,1920);height=math.ceil(total/width)
    if height>32:raise ValueError('monitor response exceeds existing native32-row band contract')
    packed=np.zeros((28,height,width,3),'<f4')
    packed.reshape(28,-1,3)[:,:total]=response.reshape(28,-1,3)
    return packed


def reference_sum(planes,weights):
    result=np.zeros(planes.shape[1:],np.float64)
    for index in np.flatnonzero(weights):result+=planes[index].astype(np.float64)*float(weights[index])
    return result


def check(root,executable,*,collect_assets=False,expected_phase_index=0):
    if type(collect_assets) is not bool:raise ValueError('explicit asset collection flag required')
    if type(expected_phase_index) is not int or not 0<=expected_phase_index<320:
        raise ValueError('explicit exact20Hz phase within the16second room cycle required')
    root=Path(root);raw=_read(root/'capture.json',64*1024);manifest=_json(raw)
    _fields(manifest,'schema kind synthetic_fixture complete scene_sha256 capture_sha256 graphics seconds values '
        'source_owned_rgba player_source_sha256 uv lod projection projection_origin transfer rows artwork_scope '
        'continuous_cycle_qualified native_qualified live_acceptance credit recovered_partial_capture rechecked_shared_probes')
    if (type(manifest['recovered_partial_capture']) is not bool
            or type(manifest['rechecked_shared_probes']) is not bool
            or manifest['recovered_partial_capture'] and not manifest['rechecked_shared_probes']):
        raise ValueError('explicit recovered-capture shared-probe recheck required')
    if (type(manifest['schema']) is not int or manifest['schema']!=1
            or manifest['kind']!='ambient-room-monitor-light-response-capture'
            or manifest['synthetic_fixture'] is not True or manifest['complete'] is not True
            or type(manifest['seconds']) not in (int,float) or manifest['seconds']!=expected_phase_index/20
            or not _digest(manifest['scene_sha256'])
            or source_digest(root/'room3d.bundle.js')!=manifest['scene_sha256']
            or source_digest(root/'room-player-display.js')!=manifest['player_source_sha256']):
        raise ValueError('exact source-owned baseline monitor response required')
    contract=sample_contract()
    if type(manifest['rows']) is not list or len(manifest['rows'])!=len(contract):
        raise ValueError('all28 basis and12 held-out monitor cases required')
    for row,expected in zip(manifest['rows'],contract):
        _fields(row,'id mask color basis black white'+(' player spherical' if not expected[3] else ''))
        if (type(row['mask']) is not int or type(row['basis']) is not bool
                or tuple(row[name] for name in ('id','mask','color','basis'))!=expected):
            raise ValueError('exact ordered independent monitor response cases required')
    first=manifest['rows'][0]
    black=cube(root,first['black']);white=cube(root,first['white'])
    mask=np.any(black!=white,axis=2);y,x=np.where(mask);count=len(x)
    if not count:raise ValueError('nonempty measured monitor footprint required')
    uv=cube(root,manifest['uv'])[mask].astype(np.float32)
    u,v=uv[:,0]+uv[:,2]/1024,uv[:,1]+uv[:,3]/1024
    ld=cube(root,manifest['lod'])[mask].astype(np.float32)
    lod=ld[:,0]+ld[:,1]+ld[:,2]/1024
    if not 0<manifest['transfer']['bytes']<=16384:
        raise ValueError('bounded256-value measured transfer JSON required')
    transfer_data=_json(file_bytes(root,manifest['transfer'],manifest['transfer']['bytes']))
    if transfer_data.get('kind')!='monitor-srgb-transfer':raise ValueError('measured upload transfer required')
    transfer=np.array(transfer_data['values'],np.float64)
    projection=np.frombuffer(projection_derivation(root,manifest),'<f4').reshape(48,74,4)
    rgba=file_bytes(root,manifest['source_owned_rgba'],640*360*4)
    pixels=np.frombuffer(rgba,np.uint8).reshape(360,640,4)
    if not np.all(pixels[:,:,3]==255):raise ValueError('opaque original prepared pixels required')
    texture=pixels[:,:,:3]
    backend=_sha(json.dumps(manifest['graphics'],sort_keys=True,separators=(',',':')).encode())
    binding=dict(scene_sha256=manifest['scene_sha256'],backend_sha256=backend,
        context_sha256=monitor_context_digest(manifest['values'],manifest['seconds']))
    with ExitStack() as cleanup:
        projector=cleanup.enter_context(MonitorProjector(projection,scene_sha256=binding['scene_sha256'],
            backend_sha256=backend,allow_fixture=True,backend='rust',native_executable=executable))
        python_projector=cleanup.enter_context(MonitorProjector(projection,scene_sha256=binding['scene_sha256'],
            backend_sha256=backend,allow_fixture=True,backend='python'))
        left,top,width,height=projector.sampling_region
        included=(x>=left)&(x<left+width)&(y>=top)&(y<top+height)
        samples={}
        def pack(row):
            b,w=cube(root,row['black']),cube(root,row['white'])
            if not np.array_equal(np.any(b!=w,axis=2),mask):
                raise ValueError('lighting changed the measured monitor footprint')
            base=b[mask,:3].astype(np.float32)
            coefficient=w[mask,:3].astype(np.float32)-base
            background=b[top:top+height,left:left+width,:3].astype(np.float32).reshape(-1,3)
            return np.concatenate((base,coefficient,background))[None,:,:]
        for row in manifest['rows']:
            if row['basis']:samples[row['id']]=pack(row)
        planes=packed_planes(samples)
        native_sum=cleanup.enter_context(NativeReferenceBands(executable,1.05))
        geometry=cleanup.enter_context(CanonicalMonitorTextureSampler(u,v,lod,
            samples['base'][0,:count],samples['base'][0,count:count*2],transfer,
            **binding,allow_fixture=True,backend='python'))
        dynamic=cleanup.enter_context(NativeDynamicCanonicalMonitor(executable,geometry._transfer,
            geometry._base,geometry._coefficient,geometry._blend,geometry._gathers))
        display=cleanup.enter_context(DisplayTransform(backend='rust',native_executable=executable))
        reports=[]
        for row in manifest['rows']:
            if row['basis']:continue
            pack(row)  # Verify held-out footprint; never use its response to fit.
            weights=response_weights(row['mask'],row['color'])
            active=np.flatnonzero(weights)
            predicted=native_sum.accumulate(np.zeros(planes.shape[1:],np.float64),len(active),
                ((0,0,float(weights[index]),planes[index]) for index in active))
            python=reference_sum(planes,weights)
            if not np.array_equal(predicted,python):raise ValueError('native monitor response accumulation differs from Python')
            total=2*count+height*width
            unpacked=predicted.reshape(-1,3)[:total]
            base,coefficient=unpacked[:count],unpacked[count:count*2]
            response=dynamic.render(texture,base=base,coefficient=coefficient)
            row_values=[{**value,'value':('on' if row['mask']&(1<<LIGHTS.index(value['channel'])) else 'off')}
                if value['channel'] in LIGHTS else {**value,'value':row['color']}
                if value['channel']=='cheerlights.color' else value for value in manifest['values']]
            row_binding={**binding,'context_sha256':monitor_context_digest(row_values,manifest['seconds'])}
            with CanonicalMonitorTextureSampler(u,v,lod,base,coefficient,transfer,
                    **row_binding,allow_fixture=True,backend='python') as python_sampler:
                python_response=python_sampler.render(texture,**row_binding)
                if not np.array_equal(response,python_response):raise ValueError('dynamic monitor filtering differs from Python')
            background=unpacked[count*2:].reshape(height,width,3)
            if not np.isfinite(background).all() or np.any(background<0):raise ValueError('negative/nonfinite monitor background')
            footprint=background.astype(np.float16)
            footprint[y[included]-top,x[included]-left]=response[included].astype(np.float16)
            projected=projector.project_region(footprint,scene_sha256=binding['scene_sha256'],backend_sha256=backend)
            python_projection=python_projector.project_region(footprint,scene_sha256=binding['scene_sha256'],backend_sha256=backend)
            if not np.array_equal(projected,python_projection):raise ValueError('native monitor projection differs from Python')
            image=display.display(projected)
            truth=np.frombuffer(file_bytes(root,row['spherical'],1920*1080*4*2),'<f2').reshape(1080,1920,4)
            expected=display_rgb(truth[530:578,468:542,:3].astype(np.float32))
            error=np.abs(image.astype(np.int16)-expected.astype(np.int16))
            cube_truth=cube(root,row['player'])[mask,:3].astype(np.float32)
            cube_error=np.abs(display_rgb(response).astype(np.int16)-display_rgb(cube_truth).astype(np.int16))
            reports.append(dict(id=row['id'],mask=row['mask'],color=row['color'],
                max_display_error=int(error.max()),channels_over_1=int(np.count_nonzero(error>1)),
                cube_max_display_error=int(cube_error.max()),
                cube_channels_over_1=int(np.count_nonzero(cube_error>1)),native_equals_python=True))
        passed=all(reference_passed(row) for row in reports)
        result=dict(schema=1,kind='ambient-room-monitor-light-response-check',
            capture_sha256=_sha(raw),scene_sha256=binding['scene_sha256'],basis_planes=28,
            phase_index=expected_phase_index,
            sampled_pixels=count,footprint=[left,top,width,height],packed_shape=list(planes.shape),
            held_out=reports,all_references_passed=passed,continuous_cycle_qualified=False,
            production_player_qualified=False,live_acceptance=False)
        if collect_assets:
            if not passed:raise ValueError('passing native held-out monitor references required before packing')
            result['_assets']={name:np.asarray(value,dtype=dtype).tobytes() for name,value,dtype in (
                ('planes',planes,'<f4'),('u',u,'<f4'),('v',v,'<f4'),('lod',lod,'<f4'),
                ('transfer',transfer,'<f8'),('x',x,'<i4'),('y',y,'<i4'),('projection',projection,'<f4'))}
        return result


if __name__=='__main__':
    if len(sys.argv)!=3:raise ValueError('Provide private monitor light capture root and absolute native executable')
    print(json.dumps(check(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
