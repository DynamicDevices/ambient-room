#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite local synthetic capacity preflight, not guest or stream acceptance."""
import json
import argparse
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / 'guest'))
from room_compositor import SparseCompositor, Sprite, LinearSparseCompositor, LinearSprite

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--linear',action='store_true')
args=parser.parse_args()
background = np.full((1080, 1920, 3), .3 if args.linear else 38, dtype=np.float32 if args.linear else np.uint8)
renderer = LinearSparseCompositor(background) if args.linear else SparseCompositor()
# Deliberate fixed synthetic workload: 48 animated, overlapping RGBA patches.
# This is not a forecast of real atlas sizes or an imposed production limit.
patch = np.empty((4, 96, 160, 4), dtype=np.float16 if args.linear else np.uint8)
patch[:, :, :, 3] = (np.arange(160,dtype=np.float32)/255 if args.linear else np.arange(160, dtype=np.uint8))[None,None,:]
patch[:, :, :, :3] = patch[:,:,:,3:4]*.7 if args.linear else 170
sprite_type=LinearSprite if args.linear else Sprite
sprites = [sprite_type(patch, (index*173) % 1920, (index*97) % 900,
                  tint='#80b0ff' if index % 3 == 0 else None) for index in range(48)]
wall, cpu = time.monotonic(), time.process_time()
for index in range(240):
    if args.linear:renderer.render(sprites,index/20)
    else:renderer.render(background, sprites, index/20)
wall, cpu = time.monotonic()-wall, time.process_time()-cpu
print(json.dumps({
    'synthetic_only': True, 'actual_guest': False, 'encoder_included': False,
    'working_space':'linear-before-ACES-sRGB' if args.linear else 'display-sRGB',
    'dimensions': [1920, 1080], 'frames': 240, 'layer_count': 48,
    'wall_seconds': round(wall, 4), 'cpu_seconds': round(cpu, 4),
    'cpu_seconds_per_video_second_at_20fps': round(cpu/12, 4),
    'unpaced_frames_per_second': round(240/wall, 2),
    'process_max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    'acceptance': 'core measurement only; actual assets, combined encoder and guest limits remain unproved',
}, separators=(',', ':')))
