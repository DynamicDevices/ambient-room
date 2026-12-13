#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Package a complete exact monitor-invariance proof; no runtime admission.

Every pose needs its own qualified comparison, identical coefficients/sampling
and twelve independent held-outs. Two matching poses never stand in for320.
This utility starts no capture, native child, encoder, network or observation.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _digest,_fields,_json,_read,_sha
from room_native_status_config import bound_asset
from room_monitor_light import MONITOR_HELD_OUT, validate_monitor_qualification
from room_monitor_cycle import validate_phase_report

GEOMETRY=('u','v','lod','transfer','x','y','projection')


def baseline_context(path,digest):
    path=Path(path);raw=_read(path,64*1024)
    if not _digest(digest) or _sha(raw)!=digest:raise ValueError('pinned monitor baseline changed')
    base=_json(raw)
    _fields(base,'schema kind synthetic_fixture scene_sha256 geometry_sha256 backend_sha256 graphics '
        'phase_index wardrobe_pose count packed_width packed_height footprint source arrays qualification_sha256')
    if (type(base) is not dict or type(base.get('schema')) is not int or base['schema']!=1
            or base.get('kind')!='ambient-room-native-monitor-light-assets'
            or base.get('synthetic_fixture') is not True
            or type(base.get('phase_index')) is not int or base['phase_index']!=0
            or not all(_digest(base.get(key)) for key in ('scene_sha256','geometry_sha256','backend_sha256','qualification_sha256'))):
        raise ValueError('exact phase-zero monitor baseline required')
    graphics=_sha(json.dumps(base['graphics'],sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    if graphics!=base['backend_sha256']:raise ValueError('baseline graphics backend changed')
    _,source=bound_asset(base['source'],path.parent,16*1024*1024)
    if _sha(source)!=base['scene_sha256']:raise ValueError('actual baseline scene changed')
    _fields(base['arrays'],'planes '+' '.join(GEOMETRY))
    # Derived from the existing monitor layout, not a new workload/resource cap.
    for row in base['arrays'].values():bound_asset(row,path.parent,28*32*1920*3*4)
    qa_raw=_read(path.parent/'qualification.json',64*1024)
    ids=list(validate_monitor_qualification(qa_raw,base['qualification_sha256'],base['scene_sha256']))
    return dict(baseline_manifest_sha256=digest,scene_sha256=base['scene_sha256'],
        geometry_sha256=base['geometry_sha256'],backend_sha256=base['backend_sha256'],case_ids=ids)


def validate_phase(raw,index,context):
    # Packaging and runtime admission must enforce exactly the same cube and
    # spherical bounds; duplicate validators previously let these drift.
    return validate_phase_report(raw,index,context)


def build_cycle(baseline,digest,reports,parent):
    context=baseline_context(baseline,digest)
    reports,parent=Path(reports),Path(parent)
    if reports.is_symlink() or parent.is_symlink() or not parent.is_dir():
        raise ValueError('explicit real report/output directories required')
    saved=[];captures=set()
    for index in range(320):
        raw=_read(reports/f'phase-{index}.json',64*1024)
        report=validate_phase(raw,index,context)
        if report['capture_sha256'] in captures:raise ValueError('distinct phase capture provenance required')
        captures.add(report['capture_sha256']);saved.append(raw)
    # Missing/failed/repeated/changed phases refuse before any destination exists.
    destination=Path(tempfile.mkdtemp(prefix='monitor-cycle-proof-',dir=parent))
    phases=[]
    for index,raw in enumerate(saved):
        name=f'phase-{index}.json'
        with (destination/name).open('xb') as file:file.write(raw)
        (destination/name).chmod(0o600)
        phases.append(dict(index=index,file=name,bytes=len(raw),sha256=_sha(raw)))
    manifest=dict(schema=1,kind='ambient-room-monitor-response-invariance-cycle',synthetic_fixture=True,
        complete=True,fps=20,period=16,**context,phases=phases,
        runtime_admission=False,guest_acceptance=False,live_acceptance=False,
        credit='h/t Hans Scharler — CheerLights Live / Dial-Up Dusk')
    raw=(json.dumps(manifest,indent=2)+'\n').encode()
    with (destination/'cycle.json').open('xb') as file:file.write(raw)
    return dict(directory=str(destination),manifest_sha256=_sha(raw),phases=320,held_out_cases=3840,
        coefficient_invariance=True,runtime_admission=False,live_acceptance=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline','reports','parent'):parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--baseline-sha256',required=True)
    args=parser.parse_args()
    print(json.dumps(build_cycle(args.baseline,args.baseline_sha256,args.reports,args.parent),sort_keys=True))
