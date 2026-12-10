#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Pack actual joint full-scene differences into disjoint spherical tiles.

This consumes synthetic finite proof captures, not household observations or a
complete live-state catalogue. Never relabel its manifests as production assets.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent/'guest'))
from room_assets import state_key
from room_state import milliseconds

root=Path(__file__).resolve().parents[1]/'artifacts/full-room-production'
capture=json.loads((root/'motion-capture.json').read_text())
if capture.get('schema')!=1 or capture.get('synthetic_fixture') is not True:
    raise ValueError('synthetic capture manifest required')
scene_sha=capture.get('scene_sha256')
if not isinstance(scene_sha,str) or len(scene_sha)!=64:
    raise ValueError('scene digest from actual capture required; do not infer it from current source')
width,height=capture['width'],capture['height']
if (width,height)!=(1920,1080):raise ValueError('actual1080p proof required')
phases=capture['phases']
if len(phases)<2 or any(abs(phases[i]-phases[i-1]-(phases[1]-phases[0]))>1e-8 for i in range(1,len(phases))):
    raise ValueError('equally spaced finite phases required')
fps=1/(phases[1]-phases[0])
if not 0<fps<=20:raise ValueError('supported sample cadence required')
output=Path(tempfile.mkdtemp(prefix='motion-atlas-',dir=root))
def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()
def mapped(path):
    if path.stat().st_size!=height*width*4*2:raise ValueError('wrong capture byte count')
    return np.memmap(path,dtype='<f2',mode='r',shape=(height,width,4))
summaries=[]
for case in capture['cases']:
    name=case['name']
    if name not in ('pets','race'):raise ValueError('known proof case required')
    directory=output/name;directory.mkdir()
    background=mapped(root/f'motion-{name}-background.rgba16')[:,:,:3].astype(np.float32)
    source=[mapped(root/f'motion-{name}-{index}.rgba16') for index in range(len(phases))]
    changed=np.zeros((height,width),dtype=bool)
    for frame in source:changed|=np.any(frame[:,:,:3].astype(np.float32)!=background,axis=2)
    np.save(directory/'background.npy',background,allow_pickle=False)
    context=hashlib.sha256(background.astype('<f4',copy=False).tobytes()).hexdigest()
    tiles=[]
    for y in range(0,height,64):
        for x in range(0,width,64):
            h,w=min(64,height-y),min(64,width-x)
            if not changed[y:y+h,x:x+w].any():continue
            pixels=np.stack([frame[y:y+h,x:x+w,:3].astype(np.float32)-background[y:y+h,x:x+w] for frame in source])
            filename=f'tile-{x}-{y}.npy';np.save(directory/filename,pixels,allow_pickle=False)
            tiles.append({'file':filename,'sha256':sha(directory/filename),'x':x,'y':y,'width':w,'height':h,'frames':len(phases)})
    manifest={'schema':1,'kind':'ambient-room-radiance-cohort','synthetic_fixture':True,
              'width':width,'height':height,'exposure':capture['exposure'],'fps':fps,'cohort':name,
              'background':{'file':'background.npy','sha256':sha(directory/'background.npy'),'context_sha256':context},
              'tiles':tiles,'case':case,'phases':phases}
    (directory/'manifest.json').write_text(json.dumps(manifest,separators=(',',':')))
    # Separate schema2 runtime-shaped envelope. Remains a diagnostic fixture:
    # the live loader must reject it without explicit offline fixture mode.
    cohort={'schema':2,'kind':'ambient-room-radiance-cohort','synthetic_fixture':True,
            'state_sha256':state_key(case['active'],max(milliseconds(row['observed_at']) for row in case['active']['records'])),
            'scene_sha256':scene_sha,
            'width':width,'height':height,'exposure':capture['exposure'],'fps':fps,'frames':len(phases),
            'background':manifest['background'],
            'tiles':[{key:value for key,value in tile.items() if key!='frames'} for tile in tiles]}
    (directory/'cohort.json').write_text(json.dumps(cohort,separators=(',',':')))
    summaries.append({'case':name,'manifest':str(directory/'manifest.json'),'tiles':len(tiles),
                      'changed_pixels':int(changed.sum()),'allocated_tile_pixels':sum(tile['width']*tile['height'] for tile in tiles),
                      'atlas_bytes':sum(path.stat().st_size for path in directory.iterdir())})
print(json.dumps({'synthetic_fixture':True,'output':str(output),'cases':summaries},separators=(',',':')))
