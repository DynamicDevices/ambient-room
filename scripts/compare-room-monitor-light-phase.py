#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Compare a separately qualified pose with a pinned phase-zero monitor model.

Prediction intentionally uses elapsed0 for phase-zero assets. It is an offline
comparison, not phase admission or an alteration of the runtime loader guard.
"""
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _json, _read, _sha
from room_compositor import display_rgb
from room_light_response import response_key
from room_monitor_light import load_monitor_light
from room_native_compositor import DisplayTransform

spec=importlib.util.spec_from_file_location('monitor_phase_packer',Path(__file__).with_name('pack-room-monitor-light-response.py'))
packer=importlib.util.module_from_spec(spec);spec.loader.exec_module(packer)


def compare(package,capture_root,phase_index,manifest_sha256,executable,max_asset_bytes):
    package,root=Path(package),Path(capture_root)
    raw=_read(package,64*1024)
    if _sha(raw)!=manifest_sha256:raise ValueError('pinned baseline monitor manifest changed')
    baseline=_json(raw)
    report=packer.checker.check(root,executable,collect_assets=True,expected_phase_index=phase_index)
    assets=report.pop('_assets')
    capture=_json(_read(root/'capture.json',64*1024))
    backend=_sha(json.dumps(capture['graphics'],sort_keys=True,separators=(',',':')).encode())
    snapshot=packer.synthetic_snapshot(capture['values'])
    if (report['scene_sha256']!=baseline['scene_sha256'] or backend!=baseline['backend_sha256']
            or response_key(snapshot,packer.NOW,baseline['wardrobe_pose'])!=baseline['geometry_sha256']):
        raise ValueError('phase comparison requires the exact source/backend/nonlighting room combination')
    expected=dict(expected_scene=baseline['scene_sha256'],expected_geometry=baseline['geometry_sha256'],
        expected_backend=baseline['backend_sha256'],expected_manifest_sha256=manifest_sha256,
        native_executable=executable,max_asset_bytes=max_asset_bytes,allow_fixture=True)
    with ExitStack() as cleanup:
        region=cleanup.enter_context(load_monitor_light(package,**expected))
        display=cleanup.enter_context(DisplayTransform(backend='rust',native_executable=executable))
        geometry={name:(len(assets[name])==region.arrays[name].nbytes
                       and assets[name]==region.arrays[name].tobytes())
                  for name in ('u','v','lod','transfer','x','y','projection')}
        same_layout=len(assets['planes'])==region.arrays['planes'].nbytes
        changed=[]
        if same_layout:
            coefficients=np.frombuffer(assets['planes'],'<f4').reshape(region.arrays['planes'].shape)
            for index,(old,new) in enumerate(zip(region.arrays['planes'],coefficients)):
                difference=np.abs(new.astype(np.float64)-old.astype(np.float64))
                if np.any(difference):changed.append(dict(plane=index,channels=int(np.count_nonzero(difference)),
                                                         max_linear_change=float(difference.max())))
        texture=np.frombuffer(packer.checker.file_bytes(root,capture['source_owned_rgba'],640*360*4),
                              np.uint8).reshape(360,640,4)[:,:,:3]
        predictions=[]
        for row in capture['rows']:
            if row['basis']:continue
            values=[{**value,'value':('on' if row['mask']&(1<<packer.checker.LIGHTS.index(value['channel'])) else 'off')}
                if value['channel'] in packer.checker.LIGHTS else {**value,'value':row['color']}
                if value['channel']=='cheerlights.color' else value for value in capture['values']]
            observed=packer.synthetic_snapshot(values)
            prepared=region.prepare(observed,packer.NOW,0.)
            prediction=display.display(region.render(texture,observed,packer.NOW,0.,prepared=prepared))
            truth=np.frombuffer(packer.checker.file_bytes(root,row['spherical'],1920*1080*4*2),'<f2').reshape(1080,1920,4)
            error=np.abs(prediction.astype(np.int16)-display_rgb(truth[530:578,468:542,:3].astype(np.float32)).astype(np.int16))
            predictions.append(dict(id=row['id'],max_display_error=int(error.max()),
                                    channels_over_1=int(np.count_nonzero(error>1))))
    return dict(schema=1,kind='ambient-room-monitor-light-phase-comparison',phase_index=phase_index,
        baseline_manifest_sha256=manifest_sha256,capture_sha256=report['capture_sha256'],
        scene_sha256=report['scene_sha256'],new_phase_references_passed=report['all_references_passed'],
        new_phase_max_display_error=max(row['max_display_error'] for row in report['held_out']),
        new_phase_cube_max_display_error=max(row['cube_max_display_error'] for row in report['held_out']),
        new_phase_cube_channels_over_1=sum(row['cube_channels_over_1'] for row in report['held_out']),
        identical_sampling_geometry=geometry,coefficient_layout_equal=same_layout,
        changed_coefficient_planes=changed,phase0_predictions=predictions,
        phase0_prediction_passed=all(row['max_display_error']<=1 for row in predictions),
        runtime_phase_guard_unchanged=True,continuous_cycle_qualified=False,live_acceptance=False)


if __name__=='__main__':
    if len(sys.argv)!=7:
        raise ValueError('Provide baseline package, capture root, exact phase index, baseline manifest SHA256, native executable and payload allowance')
    print(json.dumps(compare(sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4],sys.argv[5],int(sys.argv[6])),sort_keys=True))
