#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""Finite audio-only AAC roundtrip on local original scores. No video sender.

This does not qualify PyAV integration, CT resources, audible loop transitions,
listener acceptance or a live broadcast. It never uses network or credentials.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent/'guest'))
from room_seasonal_audio import SeasonalAudioSource,load_loop,RATE


def main():
    if len(sys.argv)!=2:raise ValueError('Provide prepared private score directory')
    root=Path(sys.argv[1]).resolve();output=root/'seasonal-switch-test.m4a'
    receipt=root/'aac-roundtrip.json'
    assert root.is_dir() and not output.exists() and not receipt.exists()
    everyday,winter=(load_loop(root/name) for name in ('everyday.wav','christmas.wav'))
    epoch=datetime.datetime(2026,12,11,3,tzinfo=datetime.timezone.utc).timestamp()*1000
    seconds=100;count=seconds*RATE
    helper={'mode':'off','at':epoch};cursor=0
    def snapshot():
        value='on' if 2<=cursor/RATE<50 or cursor/RATE>=54 else 'off'
        if value!=helper['mode']:helper.update(mode=value,at=epoch+cursor/RATE*1000)
        return {'schema':1,'records':[{'schema':1,'channel':'christmas.mode','value':helper['mode'],
            'source':'manual-helper','observed_at':datetime.datetime.fromtimestamp(helper['at']/1000,
                datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),
            'expires_at':round(helper['at'])+90000}]}
    source=SeasonalAudioSource(everyday,winter,snapshot,now=lambda:epoch+cursor/RATE*1000)
    reference=np.empty(count,dtype=np.int16)
    encoder=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n',
        '-f','s16le','-ar',str(RATE),'-ac','1','-i','pipe:0','-c:a','aac','-b:a','96k',str(output)],
        stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    selections=[]
    try:
        while cursor<count:
            pcm=source.render().reshape(-1)[:min(1024,count-cursor)]
            reference[cursor:cursor+len(pcm)]=pcm
            if not selections or selections[-1]['selection']!=source.selection:
                selections.append({'sample':cursor,'selection':source.selection})
            encoder.stdin.write(pcm.astype('<i2',copy=False).tobytes())
            cursor+=len(pcm)
        encoder.stdin.close();encoder.stdin=None
        _,errors=encoder.communicate(timeout=30)
        assert encoder.returncode==0,'audio-only AAC encoding failed'
    finally:
        if encoder.poll() is None:encoder.kill();encoder.wait()
    decoded=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(output),
        '-f','f32le','-ac','1','-ar',str(RATE),'pipe:1'],capture_output=True,timeout=30)
    assert decoded.returncode==0,'AAC decoding failed'
    pcm=np.frombuffer(decoded.stdout,dtype='<f4')
    assert count<=len(pcm)<=count+1024,'unexpected AAC duration/priming'
    signal=pcm[:count].astype(np.float64);expected=reference.astype(np.float64)/32768
    peak=float(np.max(np.abs(signal)));rms=float(np.sqrt(np.mean(signal**2)))
    correlation=float(np.corrcoef(signal,expected)[0,1])
    assert np.isfinite(signal).all() and 0<peak<1 and rms>0 and correlation>.97
    assert [step['selection'] for step in selections]==['everyday','christmas','everyday','christmas']
    assert all(abs(step['sample']/RATE-target)<1024/RATE for step,target in zip(selections,[0,2,50,54]))
    result={'ok':True,'audio_only':True,'sample_rate':RATE,'seconds':seconds,
        'decoded_samples':len(pcm),'aac_sample_peak':peak,'aac_rms':rms,'reference_correlation':correlation,
        'selections':selections,'encoded_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
        'source_sha256':hashlib.sha256((Path(__file__).parent/'guest/room_seasonal_audio.py').read_bytes()).hexdigest(),
        'pyav_ct_and_listener_qualified':False,'live_deployment':False}
    fd=os.open(receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as out:json.dump(result,out,indent=2)
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
