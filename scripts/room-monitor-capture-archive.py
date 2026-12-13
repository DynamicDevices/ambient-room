#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Lossless private monitor evidence retention; never numerical qualification.

Original captures are never changed or deleted. Recovery writes a new directory.
The exact baseline remains required: a patch is not a standalone capture.
"""
import argparse
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _digest,_fields,_json,_read,_sha

MAX_RAW=1920*1080*4*2
MAX_HEADER=64*1024
EXTRA=('room3d.bundle.js','room-player-display.js')


def plain(name):
    if type(name) is not str or not name or Path(name).name!=name or name in ('.','..'):
        raise ValueError('plain local filename required')
    return name


def descriptors(header):
    result={}
    def visit(value):
        if type(value) is dict:
            if 'file' in value:
                _fields(value,'file bytes sha256')
                name=plain(value['file'])
                if (type(value['bytes']) is not int or not 0<value['bytes']<=MAX_RAW
                        or not _digest(value['sha256'])):raise ValueError('bounded asset descriptor required')
                if name in result and result[name]!=value:raise ValueError('conflicting duplicate asset')
                result[name]=value
            else:
                for child in value.values():visit(child)
        elif type(value) is list:
            for child in value:visit(child)
    visit(header)
    if set(result)&{'capture.json','archive.json',*EXTRA}:raise ValueError('reserved asset filename')
    return result


def header_at(root):
    raw=_read(Path(root)/'capture.json',MAX_HEADER);header=_json(raw)
    if (type(header) is not dict or header.get('kind')!='ambient-room-monitor-light-response-capture'
            or header.get('complete') is not True or header.get('synthetic_fixture') is not True
            or not _digest(header.get('scene_sha256')) or not _digest(header.get('player_source_sha256'))):
        raise ValueError('complete synthetic monitor capture required')
    return raw,header


def capture_descriptors(root,header):
    result=descriptors(header)
    if 'projection_origin' in header:
        record=header['projection_origin']
        if record['bytes']>2048:raise ValueError('bounded projection origin required')
        origin=_json(verified(root,record))
        _fields(origin,'method original corrected_sha256 scene_sha256 capture_sha256 seconds')
        original=origin['original'];_fields(original,'file bytes sha256')
        if (original['file']!='projection-original.weights32'
                or type(original['bytes']) is not int or original['bytes']!=48*74*4*4
                or not _digest(original['sha256'])):
            raise ValueError('exact original projection descriptor required')
        result=descriptors([header,original])
    return result


def assets(root,header):
    result=capture_descriptors(root,header)
    for name,digest in zip(EXTRA,(header['scene_sha256'],header['player_source_sha256'])):
        raw=_read(Path(root)/name,MAX_RAW)
        if _sha(raw)!=digest:raise ValueError('actual capture source changed')
        result[name]=dict(file=name,bytes=len(raw),sha256=digest)
    return result


def verified(root,row):
    raw=_read(Path(root)/plain(row['file']),row['bytes'])
    if len(raw)!=row['bytes'] or _sha(raw)!=row['sha256']:raise ValueError('capture asset changed')
    return raw


def codec(raw,baseline,*,decode=False,limit):
    """Use the installed codec, immutable inputs and bounded pipe output/time."""
    with tempfile.NamedTemporaryFile(prefix='ambient-monitor-input-') as source, tempfile.NamedTemporaryFile(prefix='ambient-monitor-seed-') as seed, tempfile.TemporaryFile() as errors:
        source.write(raw);source.flush();seed.write(baseline);seed.flush()
        command=['/usr/bin/zstd','-q','-c','--memory=32MB',
            '--patch-from='+seed.name]
        if decode:command.append('-d')
        command.append(source.name)
        process=subprocess.Popen(command,
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=errors)
        try:
            output=bytearray();deadline=time.monotonic()+20
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout,selectors.EVENT_READ)
                while True:
                    remaining=deadline-time.monotonic()
                    if remaining<=0 or not selector.select(remaining):raise TimeoutError('bounded codec deadline')
                    block=os.read(process.stdout.fileno(),min(65536,limit+1-len(output)))
                    if not block:break
                    output.extend(block)
                    if len(output)>limit:raise ValueError('decoded/encoded asset exceeds bound')
            if process.wait(timeout=max(.001,deadline-time.monotonic())):
                errors.seek(0)
                raise ValueError('lossless patch codec failed ('+str(process.returncode)+'): '+errors.read(256).decode('utf-8','replace'))
            return bytes(output)
        finally:
            if process.poll() is None:process.kill()
            process.wait(timeout=5);process.stdout.close()


def save(path,raw):
    with Path(path).open('xb') as stream:stream.write(raw)


def archive(root,baseline,parent):
    root,baseline,parent=map(Path,(root,baseline,parent))
    header_raw,header=header_at(root);base_raw,base=header_at(baseline)
    if header['scene_sha256']!=base['scene_sha256'] or header['graphics']!=base['graphics']:
        raise ValueError('matching source and graphics baseline required')
    current=assets(root,header);seeds=assets(baseline,base)
    if set(current)!=set(seeds):raise ValueError('matching baseline asset layout required')
    destination=Path(tempfile.mkdtemp(prefix='monitor-archive-',dir=parent));rows=[]
    for index,name in enumerate(sorted(current)):
        raw=verified(root,current[name]);seed=verified(baseline,seeds[name])
        packed=codec(raw,seed,limit=len(raw)+len(raw)//256+131072)
        if codec(packed,seed,decode=True,limit=len(raw))!=raw:raise ValueError('patch recovery differs')
        filename=f'{index}.zst';save(destination/filename,packed)
        rows.append(dict(target=current[name],baseline=seeds[name],patch=dict(file=filename,bytes=len(packed),sha256=_sha(packed))))
    if _read(root/'capture.json',MAX_HEADER)!=header_raw or _read(baseline/'capture.json',MAX_HEADER)!=base_raw:
        raise ValueError('capture header changed during archive')
    save(destination/'capture.json',header_raw)
    # Recovery needs the authenticated sidecar to discover its nested asset
    # before decoding the archive layout. Keep this small descriptor verbatim.
    if 'projection_origin' in header:
        record=header['projection_origin']
        save(destination/record['file'],verified(root,record))
    manifest=dict(schema=1,kind='ambient-room-monitor-lossless-capture-archive',synthetic_fixture=True,
        baseline_capture_sha256=_sha(base_raw),capture_sha256=_sha(header_raw),codec='zstd-patch-from',files=rows,
        numerical_qualification=False,credit='h/t Hans Scharler — CheerLights Live / Dial-Up Dusk')
    save(destination/'archive.json',(json.dumps(manifest,indent=2)+'\n').encode())
    return dict(directory=str(destination),files=len(rows),raw_bytes=sum(r['target']['bytes'] for r in rows),
        patch_bytes=sum(r['patch']['bytes'] for r in rows),originals_unchanged=True,numerical_qualification=False)


def restore(root,baseline,parent):
    root,baseline,parent=map(Path,(root,baseline,parent))
    raw=_read(root/'archive.json',1024*1024);manifest=_json(raw)
    _fields(manifest,'schema kind synthetic_fixture baseline_capture_sha256 capture_sha256 codec files numerical_qualification credit')
    if (type(manifest['schema']) is not int or manifest['schema']!=1
            or manifest['kind']!='ambient-room-monitor-lossless-capture-archive'
            or manifest['synthetic_fixture'] is not True or manifest['codec']!='zstd-patch-from'
            or manifest['numerical_qualification'] is not False):raise ValueError('explicit lossless evidence archive required')
    base_raw,base=header_at(baseline);header_raw,header=header_at(root)
    if (_sha(base_raw)!=manifest['baseline_capture_sha256'] or _sha(header_raw)!=manifest['capture_sha256']):
        raise ValueError('archive/baseline header changed')
    if header['scene_sha256']!=base['scene_sha256'] or header['graphics']!=base['graphics']:
        raise ValueError('matching source and graphics baseline required')
    seeds=assets(baseline,base);expected=capture_descriptors(root,header)
    expected.update({name:dict(file=name,sha256=header[key]) for name,key in zip(EXTRA,('scene_sha256','player_source_sha256'))})
    rows=manifest['files']
    if type(rows) is not list or len(rows)!=len(expected):raise ValueError('complete archive layout required')
    seen=set()
    for index,row in enumerate(rows):
        _fields(row,'target baseline patch');target=row['target'];_fields(target,'file bytes sha256')
        name=plain(target['file'])
        if (name in seen or name not in expected or type(target['bytes']) is not int or not 0<target['bytes']<=MAX_RAW
                or not _digest(target['sha256']) or any(target[k]!=v for k,v in expected[name].items())
                or row['baseline']!=seeds.get(name)):raise ValueError('source-bound complete asset layout required')
        patch=row['patch'];_fields(patch,'file bytes sha256')
        if (patch['file']!=f'{index}.zst' or type(patch['bytes']) is not int
                or not 0<patch['bytes']<=target['bytes']+target['bytes']//256+131072
                or not _digest(patch['sha256'])):raise ValueError('bounded exact patch required')
        seen.add(name)
    destination=Path(tempfile.mkdtemp(prefix='monitor-restored-',dir=parent))
    for row in rows:
        target=row['target'];seed=verified(baseline,row['baseline']);packed=verified(root,row['patch'])
        restored=codec(packed,seed,decode=True,limit=target['bytes'])
        if len(restored)!=target['bytes'] or _sha(restored)!=target['sha256']:raise ValueError('restored asset differs')
        save(destination/target['file'],restored)
    if (_read(root/'archive.json',1024*1024)!=raw or _read(baseline/'capture.json',MAX_HEADER)!=base_raw
            or _read(root/'capture.json',MAX_HEADER)!=header_raw):raise ValueError('archive header changed during recovery')
    save(destination/'capture.json',header_raw)
    return dict(directory=str(destination),files=len(rows),restored_sha256=_sha(header_raw),numerical_qualification=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=('archive','restore'));parser.add_argument('root',type=Path)
    parser.add_argument('baseline',type=Path);parser.add_argument('parent',type=Path)
    args=parser.parse_args()
    print(json.dumps((archive if args.operation=='archive' else restore)(args.root,args.baseline,args.parent)))
