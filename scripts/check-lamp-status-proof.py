#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Extract exact-context signed status artwork; not an all-state lamp atlas."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_compositor import LinearSparseCompositor, RadiancePatch, display_rgb
from room_assets import state_key


def sha(data):return hashlib.sha256(data).hexdigest()


def validate_manifest(manifest,expected_scene,*,seconds=1.25,mask=0,color='unknown'):
    """Require one exact-context diagnostic, not merely three named pictures."""
    if not isinstance(expected_scene,str) or not re.fullmatch('[0-9a-f]{64}',expected_scene):
        raise ValueError('exact frozen scene digest required')
    if (isinstance(seconds,bool) or not isinstance(seconds,(int,float)) or not 0<=seconds<16
            or type(mask) is not int or not 0<=mask<=14 or mask&1
            or not isinstance(color,str) or not (color=='unknown' or re.fullmatch('#[0-9a-f]{6}',color))):
        raise ValueError('explicit finite phase, other-lamp mask and colour required')
    if (manifest.get('schema')!=1 or manifest.get('kind')!='ambient-room-lamp-status-proof'
            or manifest.get('synthetic_fixture') is not True or manifest.get('complete') is not True
            or manifest.get('scene_sha256')!=expected_scene
            or (manifest.get('width'),manifest.get('height'),manifest.get('seconds'))!=(1920,1080,seconds)
            or manifest.get('exposure')!=1.05 or manifest.get('mask')!=mask
            or manifest.get('color')!=color):
        raise ValueError('exact diagnostic context required')
    records=manifest.get('records')
    if not isinstance(records,list) or [row.get('state') for row in records]!=['off','unknown','unavailable']:
        raise ValueError('three ordered status captures required')
    baseline=None
    lamp_order=('lights.tall','lights.small','lights.soldering','lights.ceiling')
    lights=set(lamp_order)
    for row in records:
        if (row.get('file')!='tall-'+row['state']+'.rgba16'
                or row.get('bytes')!=1920*1080*4*2
                or not isinstance(row.get('sha256'),str)
                or not re.fullmatch('[0-9a-f]{64}',row['sha256'])):
            raise ValueError('exact capture path, size and digest required')
        values=row.get('values')
        if not isinstance(values,list) or not all(isinstance(value,dict) for value in values):
            raise ValueError('capture values required')
        channels=[value.get('channel') for value in values]
        if (not all(isinstance(channel,str) for channel in channels)
                or len(set(channels))!=len(channels)
                or not lights.union({'cheerlights.color'}).issubset(channels)):
            raise ValueError('unique lamp and colour records required')
        normalized=[]
        for value in values:
            channel=value['channel']
            expected=(row['state'] if channel=='lights.tall' else
                      ('on' if mask&(1<<lamp_order.index(channel)) else 'off') if channel in lights else color)
            if (channel in lights or channel=='cheerlights.color') and value.get('value')!=expected:
                raise ValueError('capture values disagree with diagnostic light setting')
            normalized.append({**value,'value':'off'} if channel=='lights.tall' else value)
        if baseline is None:baseline=normalized
        elif normalized!=baseline:
            raise ValueError('only tall-lamp status may change between captures')
    return records


def main(directory,expected_scene,*,seconds=1.25,mask=0,color='unknown'):
    directory=Path(directory)
    if directory.is_symlink():raise ValueError('regular capture directory required')
    manifest_path=directory/'status.json'
    if manifest_path.is_symlink() or not manifest_path.is_file():raise ValueError('regular manifest required')
    manifest_bytes=manifest_path.read_bytes();manifest=json.loads(manifest_bytes)
    records=validate_manifest(manifest,expected_scene,seconds=seconds,mask=mask,color=color)
    captures={};keys={}
    stamp='2026-12-10T08:00:00.000Z'
    now=int(datetime.datetime.fromisoformat(stamp.replace('Z','+00:00')).timestamp()*1000)
    for row in records:
        path=directory/row['file']
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=row['bytes']:
            raise ValueError('regular exact-size capture required')
        raw=path.read_bytes()
        if len(raw)!=1920*1080*4*2 or len(raw)!=row['bytes'] or sha(raw)!=row['sha256']:
            raise ValueError('capture changed')
        rgba=np.frombuffer(raw,dtype='<f2').reshape(1080,1920,4)
        if not np.isfinite(rgba).all() or not np.all(rgba[:,:,3]==1):
            raise ValueError('complete finite opaque sphere required')
        captures[row['state']]=rgba[:,:,:3].astype(np.float32)
        snapshot={'schema':1,'records':[{**value,'observed_at':stamp,
            'expires_at':now+90000} for value in row['values']]}
        keys[row['state']]=state_key(snapshot,now)
    if len(set(keys.values()))!=3:raise ValueError('unknown/unavailable must retain distinct state identity')
    compositor=LinearSparseCompositor(captures['off'],manifest['exposure'])
    proofs=[];crops=[]
    for state in ('unknown','unavailable'):
        delta=captures[state]-captures['off']
        changed=np.any(delta!=0,axis=2)
        yy,xx=np.nonzero(changed)
        if not len(xx):raise ValueError('missing status artwork')
        x,y=int(xx.min()),int(yy.min())
        width,height=int(xx.max()-x+1),int(yy.max()-y+1)
        patch=RadiancePatch(delta[None,y:y+height,x:x+width,:].copy(),x,y,
                            compositor.background_sha256)
        image=compositor.render([patch],0)
        reference=display_rgb(captures[state],manifest['exposure'])
        error=np.abs(image.astype(np.int16)-reference.astype(np.int16))
        maximum=int(error.max());different=int(np.count_nonzero(np.any(error!=0,axis=2)))
        if maximum or different:raise ValueError('status patch does not exactly reconstruct captured display')
        raw=patch.frames.astype('<f4',copy=False).tobytes()
        patch_file=state+'.patch.f32'
        with (directory/patch_file).open('xb') as out:out.write(raw)
        proofs.append(dict(state=state,bbox=[x,y,width,height],changed_pixels=int(changed.sum()),
            patch_file=patch_file,patch_bytes=len(raw),patch_sha256=sha(raw),
            target_state_sha256=keys[state],max_display_error=maximum,pixels_different=different))
        left,top=max(0,x-12),max(0,y-12)
        crops.append(Image.fromarray(reference[top:min(1080,y+height+12),left:min(1920,x+width+12)]))
    if not np.array_equal(compositor.render([],0),display_rgb(captures['off'],manifest['exposure'])):
        raise ValueError('removed label leaves stale pixels')
    preview=Image.new('RGB',(max(crop.width for crop in crops),sum(crop.height+28 for crop in crops)),(16,27,38))
    draw=ImageDraw.Draw(preview);offset=0
    for state,crop in zip(('Unknown','Unavailable'),crops):
        draw.text((6,offset+5),state,fill=(231,200,164));preview.paste(crop,(0,offset+28));offset+=crop.height+28
    preview.save(directory/'status-artwork-preview.png')
    result=dict(schema=1,synthetic_fixture=True,capture_manifest_sha256=sha(manifest_bytes),
        scene_sha256=expected_scene,source_state_sha256=keys['off'],
        background_sha256=compositor.background_sha256,width=1920,height=1080,
        seconds=manifest['seconds'],mask=mask,color=color,proofs=proofs,
        removed_label_restores_off=True,complete_phase_light_context_coverage=False,
        encoder_started=False,live_acceptance=False,preview=str(directory/'status-artwork-preview.png'))
    with (directory/'status-proof.json').open('x') as out:json.dump(result,out,indent=2)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path);parser.add_argument('expected_scene')
    parser.add_argument('--seconds',type=float,default=1.25)
    parser.add_argument('--mask',type=int,default=0)
    parser.add_argument('--color',default='unknown')
    args=parser.parse_args()
    print(json.dumps(main(args.directory,args.expected_scene,seconds=args.seconds,mask=args.mask,color=args.color)))
