#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Compare saved printing/music room contexts without admitting their reuse.

No captures, native children, browser, encoder, credentials or network. A
single-pose comparison cannot extend a motion cycle or bypass context guards.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import signal
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _read,_sha,_json
from room_compositor import display_rgb
from room_state import VALUES

spec=importlib.util.spec_from_file_location('bridge_light_reader',Path(__file__).with_name('check-room-light-interactions.py'))
reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
REGION=(468,530,74,48)  # Existing native player projector/writer, not a new mask.


def normalized_values(values,preset):
    if (type(values) is not list or len(values)!=len(VALUES)
            or any(type(row) is not dict for row in values)
            or {row.get('channel') for row in values}!=set(VALUES)):
        raise ValueError('all eighteen unique original context values required')
    result=[]
    for row in values:
        if row['channel']=='monitors.soldering':
            if row.get('value')!=preset:raise ValueError('exact printing/music source presets required')
            row={**row,'value':'explicitly-compared-soldering-preset'}
        result.append(row)
    return result


def validate_pair(before,after):
    if before['exposure']!=1.05 or after['exposure']!=1.05:
        raise ValueError('only the original1.05 display transform is compared')
    for key in ('schema','kind','synthetic_fixture','complete','case','scene_sha256',
                'graphics','width','height','exposure','strip_rows','seconds'):
        if before[key]!=after[key]:raise ValueError('same exact source/backend/pose/camera required')
    if normalized_values(before['active'],'printing')!=normalized_values(after['active'],'music'):
        raise ValueError('another nonlighting room parameter changed')
    if len(before['rows'])!=40 or len(after['rows'])!=40:raise ValueError('all forty paired cases required')
    for left,right in zip(before['rows'],after['rows']):
        if ({key:value for key,value in left.items() if key!='values'}
                !={key:value for key,value in right.items() if key!='values'}
                or normalized_values(left['values'],'printing')!=normalized_values(right['values'],'music')):
            raise ValueError('only the selected monitor preset may differ in each paired case')


def compare_strip(before,after,y,region=REGION):
    if (not isinstance(before,np.ndarray) or not isinstance(after,np.ndarray)
            or before.shape!=after.shape or before.ndim!=3 or before.shape[2]!=3
            or before.dtype!=np.float32 or after.dtype!=np.float32
            or type(y) is not int or y<0 or type(region) is not tuple or len(region)!=4
            or any(type(value) is not int or value<0 for value in region)
            or not region[2] or not region[3]
            or not np.isfinite(before).all() or not np.isfinite(after).all()
            or np.any(before<0) or np.any(after<0)):
        raise ValueError('matching finite nonnegative linear RGB strips required')
    rows,columns=np.nonzero(np.any(before!=after,axis=2))
    left,top,width,height=region
    outside=(columns<left)|(columns>=left+width)|(rows+y<top)|(rows+y>=top+height)
    visible=np.zeros(rows.size,dtype=np.bool_);maximum=0
    if rows.size:
        error=np.abs(display_rgb(before[rows,columns]).astype(np.int16)
                     -display_rgb(after[rows,columns]).astype(np.int16))
        visible=np.any(error!=0,axis=1);maximum=int(error.max())
    bounds=None if not rows.size else [int(columns.min()),int(rows.min()+y),
        int(columns.max()-columns.min()+1),int(rows.max()-rows.min()+1)]
    return dict(linear_changed_pixels=int(rows.size),outside_linear_changed_pixels=int(outside.sum()),
        display_changed_pixels=int(visible.sum()),outside_display_changed_pixels=int((visible&outside).sum()),
        max_display_change=maximum,linear_change_bounds=bounds)


def compare(before_path,after_path,source,output):
    before_path,after_path,source,output=map(Path,(before_path,after_path,source,output))
    before_raw=_read(before_path/'capture.json',1024*1024)
    after_raw=_read(after_path/'capture.json',1024*1024)
    before,before_files=reader.read_capture(before_path,scene_bundle=source)
    after,after_files=reader.read_capture(after_path,scene_bundle=source)
    if before!=_json(before_raw) or after!=_json(after_raw):
        raise ValueError('capture metadata changed at comparison startup')
    validate_pair(before,after)
    comparisons=[]
    for row in before['rows']:
        comparisons.append(dict(id=row['id'],linear_changed_pixels=0,outside_linear_changed_pixels=0,
            display_changed_pixels=0,outside_display_changed_pixels=0,max_display_change=0,linear_change_bounds=None))
    for strip,y in enumerate(range(0,1080,32)):
        left=reader.capture_strip(before,before_files,strip,y)
        right=reader.capture_strip(after,after_files,strip,y)
        for result in comparisons:
            part=compare_strip(left[result['id']],right[result['id']],y)
            for key in ('linear_changed_pixels','outside_linear_changed_pixels','display_changed_pixels','outside_display_changed_pixels'):
                result[key]+=part[key]
            result['max_display_change']=max(result['max_display_change'],part['max_display_change'])
            bounds=part['linear_change_bounds']
            if bounds is not None:
                old=result['linear_change_bounds']
                if old is not None:
                    x0,y0=min(old[0],bounds[0]),min(old[1],bounds[1])
                    bounds=[x0,y0,max(old[0]+old[2],bounds[0]+bounds[2])-x0,
                        max(old[1]+old[3],bounds[1]+bounds[3])-y0]
                result['linear_change_bounds']=bounds
        del left,right
    if (_read(before_path/'capture.json',1024*1024)!=before_raw
            or _read(after_path/'capture.json',1024*1024)!=after_raw):
        raise ValueError('capture metadata changed during comparison')
    reader.verify_scene_bundle(before['scene_sha256'],source)
    report=dict(schema=1,kind='ambient-room-monitor-context-comparison',synthetic_fixture=True,
        scene_sha256=before['scene_sha256'],graphics=before['graphics'],seconds=before['seconds'],
        printing_capture_sha256=_sha(before_raw),music_capture_sha256=_sha(after_raw),
        checker_sha256=_sha(_read(Path(__file__),1024*1024)),region=list(REGION),comparisons=comparisons,
        monitor_content_changed=any(row['display_changed_pixels'] for row in comparisons),
        all_linear_changes_inside_region=all(row['outside_linear_changed_pixels']==0 for row in comparisons),
        all_display_changes_inside_region=all(row['outside_display_changed_pixels']==0 for row in comparisons),
        runtime_admission=False,continuous_cycle_qualified=False,live_acceptance=False,
        credit='h/t Hans Scharler — CheerLights Live / Dial-Up Dusk')
    with output.open('x') as stream:json.dump(report,stream,indent=2)
    return dict(report=str(output),paired_cases=len(comparisons),seconds=before['seconds'],
        monitor_content_changed=report['monitor_content_changed'],
        all_linear_changes_inside_region=report['all_linear_changes_inside_region'],
        all_display_changes_inside_region=report['all_display_changes_inside_region'],
        outside_linear_changes=sum(row['outside_linear_changed_pixels'] for row in comparisons),
        outside_display_changes=sum(row['outside_display_changed_pixels'] for row in comparisons),
        runtime_admission=False,continuous_cycle_qualified=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('printing','music','source','output'):parser.add_argument(name,type=Path)
    args=parser.parse_args()
    def deadline(*_):raise TimeoutError('finite saved-reference comparison exceeded180seconds')
    signal.signal(signal.SIGALRM,deadline);signal.alarm(180)
    try:print(json.dumps(compare(args.printing,args.music,args.source,args.output)),flush=True)
    finally:signal.alarm(0)
