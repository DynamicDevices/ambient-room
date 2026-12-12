#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Package only reference-qualified monitor data and check the actual loader."""
from contextlib import ExitStack
import datetime
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _json, _read, _sha
from room_light_response import response_key
from room_monitor_light import load_monitor_light
from room_native_compositor import DisplayTransform
from room_state import VALUES, MAX_AGE, record
from room_compositor import display_rgb
from room_player_renderer import LightingPlayerRoomRenderer
from room_player_artwork import PreparedPlayerArtwork

spec=importlib.util.spec_from_file_location('monitor_light_check',Path(__file__).with_name('check-room-monitor-light-response.py'))
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
NOW=1796958000000


def synthetic_snapshot(values,now=NOW):
    stamp=datetime.datetime.fromtimestamp(now/1000,datetime.timezone.utc).isoformat(
        timespec='milliseconds').replace('+00:00','Z')
    records=[]
    for row in values:
        if type(row) is not dict or set(row)-{'schema','channel','source','value','unit','progress'}:
            raise ValueError('plain synthetic observations without supplied freshness required')
        observed=record({**row,'observed_at':stamp,'expires_at':now+MAX_AGE},now)
        if observed is None:raise ValueError('typed synthetic observations required')
        records.append(observed)
    if len(records)!=len(VALUES) or {row['channel'] for row in records}!=set(VALUES):
        raise ValueError('all18 unique synthetic room inputs required')
    return {'schema':1,'records':records}


def pack(root,parent,executable,*,max_asset_bytes):
    root,parent=Path(root),Path(parent)
    if (executable is None or not Path(executable).is_absolute()
            or type(max_asset_bytes) is not int or max_asset_bytes<=0):
        raise ValueError('absolute native executable and explicit payload allowance required')
    report=checker.check(root,executable,collect_assets=True)
    if report.get('all_references_passed') is not True:
        raise ValueError('passing native monitor qualification required before packing')
    assets=report.pop('_assets')
    if sum(map(len,assets.values()))>max_asset_bytes:
        raise ValueError('qualified monitor payload exceeds caller allowance')
    capture=_json(_read(root/'capture.json',64*1024))
    if _sha(_read(root/'capture.json',64*1024))!=report['capture_sha256']:
        raise ValueError('capture changed after qualification')
    state=synthetic_snapshot(capture['values'])
    pose=next(row['value'] for row in state['records'] if row['channel']=='wardrobe.door')
    if pose not in ('open','closed'):raise ValueError('explicit known synthetic wardrobe pose required')
    geometry=response_key(state,NOW,pose)
    graphics=capture['graphics']
    backend=_sha(json.dumps(graphics,sort_keys=True,separators=(',',':')).encode())
    source=_read(root/'room3d.bundle.js',max_asset_bytes)
    if _sha(source)!=report['scene_sha256']:raise ValueError('qualified scene source changed')
    directory=Path(tempfile.mkdtemp(prefix='monitor-light-native-',dir=parent))
    def save(name,data):
        with (directory/name).open('xb') as stream:stream.write(data)
        (directory/name).chmod(0o600)
        return {'file':name,'sha256':_sha(data)}
    qualified=json.dumps(report,sort_keys=True,separators=(',',':')).encode()
    save('qualification.json',qualified)
    source_row=save('room3d.bundle.js',source)
    array_rows={name:save(name+'.bin',data) for name,data in assets.items()}
    _,height,width,_=report['packed_shape']
    manifest=dict(schema=1,kind='ambient-room-native-monitor-light-assets',synthetic_fixture=True,
        scene_sha256=report['scene_sha256'],geometry_sha256=geometry,backend_sha256=backend,
        graphics=graphics,phase_index=0,wardrobe_pose=pose,count=report['sampled_pixels'],
        packed_width=width,packed_height=height,footprint=report['footprint'],source=source_row,
        arrays=array_rows,qualification_sha256=_sha(qualified))
    raw=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
    save('monitor.json',raw)
    expected=dict(expected_scene=manifest['scene_sha256'],expected_geometry=geometry,
        expected_backend=backend,expected_manifest_sha256=_sha(raw),native_executable=executable,
        max_asset_bytes=max_asset_bytes,allow_fixture=True)
    receipt=validate(directory/'monitor.json',root,expected)
    save('pack-check.json',json.dumps(receipt,sort_keys=True).encode())
    if not receipt['all_references_passed']:raise ValueError('file-loaded native monitor package failed reference gate')
    return {'directory':str(directory),'manifest_sha256':_sha(raw),'held_out_cases':len(receipt['held_out']),
        'all_references_passed':True,'continuous_cycle_qualified':False}


def validate(path,capture_root,expected,*,check_handoff=False):
    if type(check_handoff) is not bool:raise ValueError('explicit handoff check required')
    """Revalidate saved data after a loader repair, without repacking/recapture."""
    path,root=Path(path),Path(capture_root)
    raw=_read(path,64*1024)
    if _sha(raw)!=expected['expected_manifest_sha256']:raise ValueError('monitor package identity changed')
    manifest=_json(raw)
    qualified=_read(path.parent/'qualification.json',64*1024)
    if _sha(qualified)!=manifest['qualification_sha256']:raise ValueError('monitor qualification changed')
    capture_raw=_read(root/'capture.json',64*1024)
    if _sha(capture_raw)!=_json(qualified)['capture_sha256']:raise ValueError('original monitor capture changed')
    capture=_json(capture_raw)
    executable=expected['native_executable']
    reports=[]
    with ExitStack() as cleanup:
        region=cleanup.enter_context(load_monitor_light(path,**expected))
        display=cleanup.enter_context(DisplayTransform(backend='rust',native_executable=executable))
        texture=np.frombuffer(checker.file_bytes(root,capture['source_owned_rgba'],640*360*4),np.uint8).reshape(360,640,4)[:,:,:3]
        # Fixed source-owned artwork isolates this new handoff from the future
        # audio-clock producer. It does not claim now-playing acceptance.
        if check_handoff:
            playback=dict(status='playing',playing=True,levels=None,
                tracks=[dict(id='diagnostic',title='Original diagnostic artwork',durationSeconds=1)],
                index=0,elapsedSeconds=0,transitionTitle=None)
            artwork=object.__new__(PreparedPlayerArtwork)
            artwork.texture=lambda *args,**kwargs:texture
            base_image=None
            adapter=cleanup.enter_context(LightingPlayerRoomRenderer(
                lambda *args:base_image,region,artwork,allow_fixture=True,native_executable=executable))
        for row in capture['rows']:
            if row['basis']:continue
            values=[{**value,'value':('on' if row['mask']&(1<<checker.LIGHTS.index(value['channel'])) else 'off')}
                if value['channel'] in checker.LIGHTS else {**value,'value':row['color']}
                if value['channel']=='cheerlights.color' else value for value in capture['values']]
            observed=synthetic_snapshot(values)
            prepared=region.prepare(observed,NOW,0.)
            if prepared.linear.flags.writeable:raise ValueError('prepared monitor lighting is not immutable')
            if region.prepare(observed,NOW,0.) is not prepared:raise ValueError('unchanged monitor preparation was not reused')
            output=display.display(region.render(texture,observed,NOW,0.,prepared=prepared))
            truth=np.frombuffer(checker.file_bytes(root,row['spherical'],1920*1080*4*2),'<f2').reshape(1080,1920,4)
            expected_image=display_rgb(truth[530:578,468:542,:3].astype(np.float32))
            if check_handoff:
                base_image=display_rgb(truth[:,:,:3].astype(np.float32))
                adapter.prepare(observed,NOW,0.,playback)
                if (adapter._preparer.wait_current(2.) is None
                        or adapter._artwork_preparer.wait_current(2.) is None):
                    raise ValueError('monitor handoff startup preparation failed')
                before=region.stats['preparations']
                complete=adapter(observed,NOW,0.,playback)
                if region.stats['preparations']!=before or complete.flags.writeable:
                    raise ValueError('handoff prepared inline or returned writable frame')
                output=complete[530:578,468:542]
                restored=complete.copy();restored[530:578,468:542]=base_image[530:578,468:542]
                if not np.array_equal(restored,base_image):
                    raise ValueError('monitor handoff changed unrelated room pixels')
            error=np.abs(output.astype(np.int16)-expected_image.astype(np.int16))
            reports.append(dict(id=row['id'],max_display_error=int(error.max()),channels_over_1=int(np.count_nonzero(error>1))))
        stats=dict(region.stats)
        payload_bytes=sum(array.nbytes for array in region.arrays.values())
        children=[region._sum.process,region._native.process,region._projector._native.process]
    if any(process.returncode!=0 for process in children):raise ValueError('native packaged monitor did not close normally')
    passed=all(row['max_display_error']<=1 for row in reports)
    receipt=dict(schema=1,kind='ambient-room-native-monitor-light-package-check',
        manifest_sha256=_sha(raw),scene_sha256=manifest['scene_sha256'],geometry_sha256=manifest['geometry_sha256'],
        backend_sha256=manifest['backend_sha256'],payload_bytes=payload_bytes,held_out=reports,
        all_references_passed=passed,stats=stats,native_children_closed=True,
        preparation_immutable=True,frame_path_prepares_inline=False,
        room_handoff_checked=check_handoff,audio_clock_artwork_qualified=False,
        continuous_cycle_qualified=False,production_player_qualified=False,live_acceptance=False)
    return receipt


if __name__=='__main__':
    if len(sys.argv)!=5:raise ValueError('Provide private capture root, output parent, absolute native executable and payload allowance in bytes')
    print(json.dumps(pack(sys.argv[1],sys.argv[2],sys.argv[3],max_asset_bytes=int(sys.argv[4])),sort_keys=True))
