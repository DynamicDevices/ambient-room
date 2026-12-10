#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite pixel check of the actual offline sphere/layer fixture exports."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent/'guest'))
from room_compositor import Sprite,SparseCompositor,LinearSprite,LinearSparseCompositor,RadiancePatch,display_rgb

if any(argument!='--production' for argument in sys.argv[1:]):
    raise ValueError('only --production is supported')
root = Path(__file__).resolve().parents[1] / 'artifacts'
if '--production' in sys.argv:
    root = root / 'full-room-production'
layer_image = Image.open(root / 'whole-room-panda-layer-local.png').convert('RGBA')
layer = np.asarray(layer_image)
full = np.asarray(Image.open(root / 'whole-room-sphere-local.png').convert('RGB'))
absent = np.asarray(Image.open(root / 'whole-room-panda-absent-layer-local.png').convert('RGBA'))
if absent[:, :, 3].any():
    raise ValueError('absent object export leaked other room geometry')
if layer.shape[:2] != full.shape[:2]:
    raise ValueError('export dimensions disagree')
opaque = layer[:, :, 3] == 255
transparent = layer[:, :, 3] == 0
if not opaque.any() or not transparent.any():
    raise ValueError('object layer must have both real object pixels and transparency')
error = np.abs(layer[:, :, :3][opaque].astype(int) - full[opaque].astype(int))
# The two GPU output paths can round an 8-bit channel one step differently.
if error.max() > 1:
    raise ValueError('opaque export pixels do not match the spherical scene')
bounds = layer_image.getbbox()
layer_image.crop(bounds).save(root / 'whole-room-panda-sprite-local.png')
background=np.asarray(Image.open(root/'whole-room-panda-absent-sphere-local.png').convert('RGB'))
reconstructed=SparseCompositor(full.shape[1],full.shape[0]).render(background,[Sprite(layer[None],0,0)],0)
Image.fromarray(reconstructed).save(root/'whole-room-panda-reconstructed-local.png')
reconstruction_error=np.abs(reconstructed.astype(int)-full.astype(int))
def load_linear(name):
    return np.fromfile(root/f'whole-room-{name}-linear.rgba16',dtype='<f2').reshape(full.shape[0],full.shape[1],4)
linear_reference=load_linear('reference')
linear_background=load_linear('background')
linear_panda=load_linear('panda')
linear_result=LinearSparseCompositor(linear_background[:,:,:3]).render([LinearSprite(linear_panda[None],0,0)],0)
Image.fromarray(linear_result).save(root/'whole-room-panda-linear-reconstructed-local.png')
linear_error=np.abs(linear_result.astype(int)-full.astype(int))
linear_display_error=np.abs(display_rgb(linear_reference[:,:,:3]).astype(int)-full.astype(int))
delta=linear_reference[:,:,:3].astype(np.float32)-linear_background[:,:,:3].astype(np.float32)
ys,xs=np.nonzero(np.any(delta!=0,axis=2))
if not len(xs):raise ValueError('reference must contain an actual object/light difference')
x0,y0,x1,y1=int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)
patch_pixels=delta[y0:y1,x0:x1].copy()[None]
radiance_renderer=LinearSparseCompositor(linear_background[:,:,:3])
radiance_result=radiance_renderer.render([RadiancePatch(patch_pixels,x0,y0,radiance_renderer.background_sha256)],0)
Image.fromarray(radiance_result).save(root/'whole-room-panda-radiance-reconstructed-local.png')
np.save(root/'whole-room-panda-radiance-patch.npy',patch_pixels,allow_pickle=False)
radiance_error=np.abs(radiance_result.astype(int)-full.astype(int))
radiance_working_error=np.abs(radiance_renderer.working-linear_reference[:,:,:3].astype(np.float32))
if radiance_working_error.max()!=0:raise ValueError('radiance patch does not reconstruct the exact exported linear scene')
if radiance_error.max()>linear_display_error.max():raise ValueError('radiance reconstruction exceeds the measured output-transform error')
print(json.dumps({'synthetic_only': True, 'opaque_pixels': int(opaque.sum()),
                  'transparent_pixels': int(transparent.sum()),
                  'opaque_reference_max_error': int(error.max()),
                  'opaque_reference_mean_error': round(float(error.mean()), 4),
                  'crop_bounds': list(bounds),
                  'sprite_artifact': 'artifacts/whole-room-panda-sprite-local.png',
                  'reconstruction_max_error':int(reconstruction_error.max()),
                  'reconstruction_mean_error':round(float(reconstruction_error.mean()),6),
                  'reconstruction_pixels_over_one':int((reconstruction_error.max(axis=2)>1).sum()),
                  'linear_reconstruction_max_error':int(linear_error.max()),
                  'linear_reconstruction_mean_error':round(float(linear_error.mean()),6),
                  'linear_reconstruction_pixels_over_one':int((linear_error.max(axis=2)>1).sum()),
                  'linear_reference_transform_max_error':int(linear_display_error.max()),
                  'radiance_patch_bounds':[x0,y0,x1,y1],
                  'radiance_patch_bytes':int(patch_pixels.nbytes),
                  'radiance_reconstruction_max_error':int(radiance_error.max()),
                  'radiance_reconstruction_mean_error':round(float(radiance_error.mean()),6),
                  'radiance_linear_max_error':float(radiance_working_error.max()),
                  'background_sha256':radiance_renderer.background_sha256,
                  'remaining': 'partial-alpha reconstruction, shadows, changing lighting and complete atlases not qualified'}, separators=(',', ':')))
