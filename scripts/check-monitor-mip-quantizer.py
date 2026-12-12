#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite numerical qualification, not a room/encoder performance benchmark."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_monitor_texture import _mip_thresholds, _encoded_indices


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exhaustive-f32',action='store_true')
    args=parser.parse_args()
    results=[]
    for precision,floating,integer in ((4,np.float32,np.uint32),(8,np.float64,np.uint64)):
        thresholds=_mip_thresholds(precision)
        # Dense neighbourhoods also check numerical non-monotonicity around
        # boundaries; this is not exhaustive float64-domain qualification.
        bits=(thresholds.astype(np.int64)[:,None]+np.arange(-1024,1025,dtype=np.int64)[None,:]).astype(integer)
        samples=np.concatenate((bits.ravel().view(floating),
                                np.random.default_rng(42).random(100000).astype(floating)))
        actual=np.searchsorted(thresholds,samples.view(integer).astype(np.uint64),side='right')
        if not np.array_equal(actual,_encoded_indices(samples)):
            raise ValueError('monitor reference boundary/sample mismatch')
        results.append(dict(precision_bytes=precision,near_boundary_and_random_values=len(samples)))
    exhaustive=0
    if args.exhaustive_f32:
        end=int(np.array(1,np.float32).view(np.uint32))+1
        thresholds=_mip_thresholds(4)
        for start in range(0,end,1<<19):
            bits=np.arange(start,min(start+(1<<19),end),dtype=np.uint32)
            actual=np.searchsorted(thresholds,bits,side='right')
            if not np.array_equal(actual,_encoded_indices(bits.view(np.float32))):
                raise ValueError('exhaustive monitor float32 quantizer mismatch')
            exhaustive+=len(bits)
    source=Path(__file__).parent/'guest/room_monitor_texture.py'
    with source.open('rb') as handle: source_sha=hashlib.file_digest(handle,'sha256').hexdigest()
    print(json.dumps(dict(numpy_version=np.__version__,source_sha256=source_sha,
        sampled=results,exhaustive_f32_values=exhaustive,equal=True,full_room_qualified=False),sort_keys=True))


if __name__=='__main__':main()
