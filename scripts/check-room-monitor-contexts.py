#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Compare source-matched measured monitor contexts; never relax admission."""
import importlib.util
from contextlib import ExitStack
import json
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _digest, _fields, _json, _read, _sha
from room_canonical_monitor import CanonicalMonitorTextureSampler, NativeDynamicCanonicalMonitor
from room_player_renderer import monitor_context_digest

spec=importlib.util.spec_from_file_location('monitor_reference',Path(__file__).with_name('check-room-monitor-sampling.py'))
reference=importlib.util.module_from_spec(spec);spec.loader.exec_module(reference)


def difference(first,second,dtype):
    a,b=np.frombuffer(first,dtype=dtype),np.frombuffer(second,dtype=dtype)
    if a.shape!=b.shape:return {'same':False,'aligned':False}
    return {'same':first==second,'aligned':True,
        'different_values':int(np.count_nonzero(a!=b)),
        'max_abs_error':float(np.max(np.abs(a.astype(np.float64)-b.astype(np.float64)),initial=0))}


def components(result):
    assets=result.pop('_assets')
    left,top,width,height=result['cube_footprint']
    black=np.frombuffer(assets.pop('black_cube'),'<f2').reshape(1024,1024,3)
    assets['background']=black[top:top+height,left:left+width].tobytes()
    return assets


class DynamicComparison:
    """One real native worker; explicit measured geometry invariance only."""
    def __init__(self,executable):
        self.executable=executable;self.native=None;self.signature=None;self.calls=0

    def compare(self,captured,result,path):
        arrays=result['_assets'];count=result['sampled_pixels']
        backend=_sha(json.dumps(captured['graphics'],sort_keys=True,separators=(',',':')).encode())
        signature=(captured['scene_sha256'],backend,
            *(arrays[key] for key in ('u','v','lod','transfer','x','y','projection')))
        if self.signature is not None and signature!=self.signature:
            raise ValueError('dynamic monitor geometry/backend changed; no alias permitted')
        vector=lambda key:np.frombuffer(arrays[key],'<f4')
        base=vector('base').reshape(count,3);coefficient=vector('coefficient').reshape(count,3)
        binding=dict(scene_sha256=captured['scene_sha256'],backend_sha256=backend,
            context_sha256=monitor_context_digest(captured['values'],captured['seconds']))
        with CanonicalMonitorTextureSampler(vector('u'),vector('v'),vector('lod'),base,coefficient,
                np.frombuffer(arrays['transfer'],'<f8'),**binding,allow_fixture=True,backend='python') as python:
            if self.native is None:
                self.native=NativeDynamicCanonicalMonitor(self.executable,python._transfer,
                    python._base,python._coefficient,python._blend,python._gathers)
                self.signature=signature
            player=next(row for row in captured['records'] if row['kind']=='player')
            if player['original_rgba_file']!='player-original.rgba8':
                raise ValueError('exact source-owned prepared artwork required')
            raw=_read(path/player['original_rgba_file'],640*360*4)
            if _sha(raw)!=player['original_rgba_sha256']:
                raise ValueError('original prepared artwork changed')
            texture=np.frombuffer(raw,np.uint8).reshape(360,640,4)[:,:,:3]
            actual=self.native.render(texture,base=base,coefficient=coefficient)
            expected=python.render(texture,**binding)
            if not np.array_equal(actual,expected):raise ValueError('dynamic Rust sampler differs from independent reference')
            self.calls+=1
            return dict(matches_independent_reference=True,max_linear_error=0.,
                same_worker_as_previous=self.calls>1)

    def close(self):
        if self.native is not None:self.native.close()


def check(root,native_executable,*,dynamic=False):
    if type(dynamic) is not bool:raise ValueError('explicit dynamic diagnostic flag required')
    with ExitStack() as cleanup:
        comparator=DynamicComparison(native_executable) if dynamic else None
        if comparator is not None:cleanup.callback(comparator.close)
        return check_contexts(root,native_executable,comparator)


def check_contexts(root,native_executable,comparator):
    root=Path(root)
    manifest=_json(_read(root/'contexts.json',16384))
    _fields(manifest,'schema kind synthetic_fixture complete scene_sha256 directories native_qualified live_acceptance')
    cases=((0,0),(6,0),(9,15),(11.5,15))
    if (type(manifest['schema']) is not int or manifest['schema']!=1
            or manifest['kind']!='ambient-room-monitor-context-probe'
            or manifest['synthetic_fixture'] is not True or manifest['complete'] is not True
            or not _digest(manifest['scene_sha256'])
            or type(manifest['directories']) is not list or len(manifest['directories'])!=len(cases)):
        raise ValueError('complete four-context synthetic probe required')
    reports=[];baseline=None;fixed_values=None
    lights=('lights.tall','lights.small','lights.soldering','lights.ceiling')
    types={'u':'<f4','v':'<f4','lod':'<f4','base':'<f4','coefficient':'<f4',
        'transfer':'<f8','x':'<i4','y':'<i4','projection':'<f4','background':'<f2'}
    for row,case in zip(manifest['directories'],cases):
        _fields(row,'directory seconds mask manifest_sha256')
        path=Path(row['directory'])
        if (path.parent.resolve()!=root.resolve() or path.is_symlink()
                or type(row['mask']) is not int or type(row['seconds']) not in (int,float)
                or (row['seconds'],row['mask'])!=case):
            raise ValueError('exact local context identity required')
        raw=_read(path/'sampling.json',16384)
        captured=_json(raw)
        if _sha(raw)!=row['manifest_sha256'] or captured['scene_sha256']!=manifest['scene_sha256']:
            raise ValueError('context source or manifest changed')
        if captured['seconds']!=row['seconds']:raise ValueError('context phase changed')
        values={value['channel']:value for value in captured['values']}
        if any(values[channel]['value']!=('on' if row['mask']&(1<<bit) else 'off')
                for bit,channel in enumerate(lights)):
            raise ValueError('captured lights contradict context identity')
        nonlight=[value for value in captured['values'] if value['channel'] not in lights]
        if fixed_values is None:fixed_values=nonlight
        elif nonlight!=fixed_values:raise ValueError('non-light context changed in parameter probe')
        report={'seconds':row['seconds'],'mask':row['mask'],'manifest_sha256':row['manifest_sha256']}
        try:
            measured=reference.check(path,native_executable=native_executable,collect_assets=True)
            if comparator is not None:report['dynamic']=comparator.compare(captured,measured,path)
            arrays=components(measured)
            report.update(reference_passed=True,reference=measured)
            if baseline is None:baseline=arrays
            report['vs_first']={key:difference(baseline[key],arrays[key],types[key]) for key in types}
        except Exception as error:
            # Keep failures as failures, not an apparent invariant from a subset.
            report.update(reference_passed=False,error_type=type(error).__name__,error=str(error))
        reports.append(report)
    all_pass=all(row['reference_passed'] for row in reports)
    return {'schema':1,'kind':'ambient-room-monitor-context-comparison',
        'scene_sha256':manifest['scene_sha256'],'contexts':reports,'all_references_passed':all_pass,
        'same_across_cases':{key:all_pass and all(row['vs_first'][key]['same'] for row in reports) for key in types},
        'dynamic_monitor_verified':comparator is not None and all_pass and comparator.calls==len(cases),
        'dynamic_worker_count':int(comparator is not None and comparator.native is not None),
        'continuous_cycle_qualified':False,'parameterised_renderer_qualified':False,'live_acceptance':False}


if __name__=='__main__':
    if len(sys.argv) not in (3,4) or len(sys.argv)==4 and sys.argv[3]!='--dynamic':
        raise ValueError('Provide private probe root, absolute native executable and optional --dynamic')
    print(json.dumps(check(Path(sys.argv[1]),sys.argv[2],dynamic=len(sys.argv)==4),sort_keys=True))
