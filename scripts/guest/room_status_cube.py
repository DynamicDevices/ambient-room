# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Experimental opaque status composition before spherical projection.

Only the measured -Z cube region is supported. Caller owns asset validation,
freshness, exact context admission and projection. Not a complete status atlas;
fixture admission is explicit, and the live motion adapter remains unchanged.
"""
import numpy as np

from room_animation_assets import _digest
from room_light_response import response_weights,evaluate_response
from room_native_compositor import NativeProjection


class CubeStatusRenderer:
    def __init__(self,unknown,unavailable,*,scene_sha256,geometry_sha256,allow_fixture=False):
        if allow_fixture is not True or not _digest(scene_sha256) or not _digest(geometry_sha256):
            raise ValueError('explicit diagnostic admission and exact scene/context required')
        self.scene_sha256=scene_sha256
        self.geometry_sha256=geometry_sha256
        self._layers={}
        for state,array in (('unknown',unknown),('unavailable',unavailable)):
            if (not isinstance(array,np.ndarray) or array.shape!=(90,210,4)
                    or array.dtype not in (np.float16,np.float32)
                    or not np.isfinite(array).all() or (array<0).any()
                    or (array>65504).any()
                    or not np.all((array[:,:,3]==0)|(array[:,:,3]==1))
                    or np.any(array[:,:,:3][array[:,:,3]==0]!=0)):
                raise ValueError('finite opaque/absent exact cube status layer required')
            # Retain independent immutable storage, not caller-owned views.
            self._layers[state]=np.frombuffer(array.astype('<f2').tobytes(),dtype='<f2').reshape(90,210,4)

    def compose(self,background,state,*,scene_sha256,geometry_sha256,mask):
        if (scene_sha256!=self.scene_sha256 or geometry_sha256!=self.geometry_sha256
                or state not in ('on','off','unknown','unavailable')
                or type(mask) is not int or not 0<=mask<=15
                or state in ('unknown','unavailable') and mask&1):
            raise ValueError('matching admitted context and honest lamp mask required')
        if (not isinstance(background,np.ndarray) or background.shape!=(90,210,3)
                or background.dtype not in (np.float16,np.float32)
                or not np.isfinite(background).all() or (background<0).any()
                or (background>65504).any()):
            raise ValueError('finite exact background region required')
        if state in self._layers:
            layer=self._layers[state]
            result=np.where(layer[:,:,3:4]==1,layer[:,:,:3],background)
        else:result=background
        # Match the existing HalfFloat cube storage, without display clipping.
        return np.frombuffer(result.astype('<f2').tobytes(),dtype='<f2').reshape(90,210,3)


class CubeStatusProjector:
    """Fixed camera/backend projection measured with independent one-hot texels.

    No colour fitting and no assumption about a GPU's fractional filter bits.
    Only the measured region is supported; caller owns asset/hash admission.
    """
    def __init__(self,weights,*,scene_sha256,backend_sha256,allow_fixture=False,
                 backend='rust',native_executable=None):
        if (allow_fixture is not True or not _digest(scene_sha256) or not _digest(backend_sha256)
                or not isinstance(weights,np.ndarray) or weights.shape!=(33,106,4)
                or weights.dtype!=np.float32 or not np.isfinite(weights).all()
                or (weights<0).any() or (weights>1).any()
                or not np.all(np.abs(weights.sum(axis=2)-1)<=4*np.finfo(np.float32).eps)):
            raise ValueError('explicit bound diagnostic and normalized float32 weights required')
        if backend not in ('python','rust') or backend=='python' and native_executable is not None:
            raise ValueError('explicit Rust or Python reference projection required')
        self.scene_sha256=scene_sha256;self.backend_sha256=backend_sha256
        lon=((np.arange(970,1076,dtype=np.float32)+.5)/1920-.5)*np.float32(6.28318530718)
        lat=(.5-(np.arange(488,521,dtype=np.float32)+.5)/1080)*np.float32(3.14159265359)
        dx=np.sin(lon)[None,:]*np.cos(lat)[:,None]
        dy=np.sin(lat)[:,None]*np.ones((1,106),np.float32)
        dz=-np.cos(lon)[None,:]*np.cos(lat)[:,None]
        if np.any(np.abs(dz)<np.maximum(np.abs(dx),np.abs(dy))):
            raise ValueError('status region leaves measured face')
        x=np.floor((-dx/np.abs(dz)+1)*512-.5-300).astype(np.int32)
        y=np.floor((-dy/np.abs(dz)+1)*512-.5-420).astype(np.int32)
        if (x<0).any() or (y<0).any() or (x+1>=210).any() or (y+1>=90).any():
            raise ValueError('status sampling leaves measured cube region')
        def owned(array):return np.frombuffer(array.tobytes(),dtype=array.dtype).reshape(array.shape)
        self._x=owned(x);self._y=owned(y)
        yy,xx=np.indices(x.shape)
        self._weights=tuple(owned(weights[yy,xx,((y+oy)%2)*2+(x+ox)%2][:,:,None])
            for ox,oy in ((0,0),(1,0),(0,1),(1,1)))

        self._projection_weights=np.frombuffer(np.stack(self._weights,axis=-1).tobytes(),
                                               dtype=np.float32).reshape(-1,4)
        self._native=NativeProjection(native_executable) if backend=='rust' else None

    def project(self,cube,*,scene_sha256,backend_sha256):
        if (scene_sha256!=self.scene_sha256 or backend_sha256!=self.backend_sha256
                or not isinstance(cube,np.ndarray) or cube.shape!=(90,210,3)
                or cube.dtype not in (np.float16,np.float32) or not np.isfinite(cube).all()
                or (cube<0).any() or (cube>65504).any()):
            raise ValueError('matching scene/backend and finite cube region required')
        x,y=self._x,self._y
        if self._native is not None:
            samples=np.stack((cube[y,x],cube[y,x+1],cube[y+1,x],cube[y+1,x+1]),
                             axis=-2).astype(np.float32).reshape(-1,4,3)
            return self._native.project(samples,self._projection_weights).reshape(33,106,3)
        result=(cube[y,x]*self._weights[0]+cube[y,x+1]*self._weights[1]
                +cube[y+1,x]*self._weights[2]+cube[y+1,x+1]*self._weights[3])
        return np.frombuffer(result.astype('<f4').tobytes(),dtype='<f4').reshape(33,106,3)

    def close(self):
        if self._native is not None:self._native.close()

    def __enter__(self):return self

    def __exit__(self,*_):self.close()


class CubeLightingBackground:
    """Prepare one admitted frozen-pose cube background off the writer path.

    The response is an already validated trusted FrozenLightResponse; its
    bounded private strip decoder is reused. Caller owns loading, freshness,
    worker scheduling and the region/backend sidecar. No motion catalogue here.
    """
    def __init__(self,response,*,allow_fixture=False):
        if (allow_fixture is not True or response.kind!='ambient-room-frozen-pose-light-response'
                or (response.width,response.height)!=(210,90)
                or not _digest(response.scene_sha256) or not _digest(response.geometry_sha256)
                or not callable(getattr(response,'_decode',None))):
            raise ValueError('explicit admitted cube response required')
        self.response=response

    def prepare(self,mask,color,*,scene_sha256,geometry_sha256,seconds):
        response=self.response
        if (scene_sha256!=response.scene_sha256 or geometry_sha256!=response.geometry_sha256
                or type(seconds) not in (int,float) or seconds!=response.seconds):
            raise ValueError('exact frozen cube response context/phase required')
        weights=response_weights(mask,color)
        result=np.empty((90,210,3),np.float32)
        for row in response.strips:
            result[row['y']:row['y']+row['height']]=evaluate_response(response._decode(row),weights)
        if not np.isfinite(result).all() or (result<0).any() or (result>65504).any():
            raise ValueError('cube response exceeds finite HalfFloat range')
        return np.frombuffer(result.astype('<f2').tobytes(),dtype='<f2').reshape(90,210,3)
