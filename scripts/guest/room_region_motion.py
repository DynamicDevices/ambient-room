# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Experimental scene-linear motion for small preprojection status regions.

Reuses native manifest/phase admission, exclusive reference preparation and
selection freshness. No full-room/live admission, worker, capture or networking.
The caller binds the cube-region/backend sidecar and owns the one writer.
"""
import os
import stat

import numpy as np

from room_animation_assets import _sha
from room_light_incremental import ReferenceLighting
from room_light_response import response_weights
from room_lz4 import decompress_into
from room_motion_lighting import MotionLightResponse
from room_native_compositor import NativeReferenceBands, CompressedMotionCorrection


class LinearRegionMotionResponse(MotionLightResponse):
    def __init__(self,path,reference_path,*,expected_size=(210,90),allow_fixture=False,
                 backend='rust',native_executable=None,**options):
        if (allow_fixture is not True or type(expected_size) is not tuple or len(expected_size)!=2
                or any(type(value) is not int or value<=0 for value in expected_size)
                or expected_size[0]>210 or expected_size[1]>90):
            raise ValueError('explicit diagnostic small-region admission required')
        super().__init__(path,reference_path,expected_size=expected_size,allow_fixture=True,
                         backend=backend,native_executable=native_executable,**options)
        # Additional full-region linear candidate plus immutable float32 result.
        # Retain native conservative accounting and its separate detach allowance.
        self.payload_peak_bytes+=self.width*self.height*3*12
        if self.payload_peak_bytes>self._max_asset_bytes:
            self.close()
            raise ValueError('caller allowance must cover linear region workspace')

    def _motion_kernel(self, executable):
        # Dedicated writer-owned linear kernel, NOT the preparation worker's
        # reference pipe. This stage must stay linear until later projection.
        return NativeReferenceBands(executable, self._reference.exposure)

    def render(self,mask,color,index,*,prepared=None):
        weights=response_weights(mask,color).astype(np.float64)
        reference=self._reference
        if (self._external_preparation is not True or type(prepared) is not ReferenceLighting
                or prepared.response_manifest_sha256!=reference.manifest_sha256
                or prepared.scene_sha256!=reference.scene_sha256
                or prepared.geometry_sha256!=reference.geometry_sha256
                or prepared.exposure!=reference.exposure
                or prepared.weights!=weights.tobytes()
                or not isinstance(prepared.linear,np.ndarray) or prepared.linear.dtype!=np.float64
                or prepared.linear.shape!=(self.height,self.width,3) or prepared.linear.flags.writeable
                or not np.isfinite(prepared.linear).all() or (prepared.linear<0).any()
                or not isinstance(prepared.image,np.ndarray) or prepared.image.dtype!=np.uint8
                or prepared.image.shape!=prepared.linear.shape or prepared.image.flags.writeable):
            raise ValueError('matching immutable committed region snapshot required')
        phase=self._phase(index)  # Reject bool, missing phases, changed metadata.
        linear=prepared.linear.copy()
        try:
            with os.fdopen(os.open(self.directory/phase['payload_file'],
                    os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
                info=os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size!=phase['payload_bytes']:
                    raise ValueError('exact regular phase payload required')
                bands={}
                for block in phase['blocks']:
                    if weights[block['plane']]!=0:
                        bands.setdefault(block['band'],[]).append(block)
                for band,blocks in bands.items():
                    def corrections():
                        for block in blocks:
                            stream.seek(block['offset']);encoded=stream.read(block['compressed_bytes'])
                            if len(encoded)!=block['compressed_bytes'] or _sha(encoded)!=block['sha256']:
                                raise ValueError('delta block length/digest changed')
                            if self._native is not None:
                                yield CompressedMotionCorrection(block['x'],block['y']-band,
                                    block['width'],block['height'],float(weights[block['plane']]),encoded)
                            else:
                                raw=decompress_into(encoded,self._workspace,block['raw_bytes'])
                                values=np.frombuffer(raw,dtype='<f8').reshape(block['height'],block['width'],3)
                                if not np.isfinite(values).all():
                                    raise ValueError('finite signed region motion required')
                                yield block['x'],block['y']-band,float(weights[block['plane']]),values
                                del values,raw
                            self.stats['blocks_read']+=1
                            del encoded
                    if self._native is not None:
                        linear[band:band+32]=self._native.accumulate(linear[band:band+32],len(blocks),corrections())
                    else:
                        for x,y,weight,values in corrections():
                            h,w,_=values.shape
                            linear[band+y:band+y+h,x:x+w]+=values*weight
        except OSError as error:
            raise ValueError('missing or unsafe region motion payload') from error
        if not np.isfinite(linear).all() or (linear<0).any() or (linear>65504).any():
            raise ValueError('region exceeds finite nonnegative HalfFloat range; no clipping')
        result=np.frombuffer(linear.astype('<f4').tobytes(),dtype='<f4').reshape(linear.shape)
        self.stats['frames']+=1
        return result
