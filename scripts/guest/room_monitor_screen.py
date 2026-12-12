# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Fixture-only player artwork -> cube response -> spherical monitor region.

Retains only the measured cube footprint, not a full face. This is not a room
state adapter, a production renderer or an audio-clock/artwork producer.
"""
import numpy as np
from room_monitor_projector import MonitorProjector
from room_monitor_texture import MonitorTextureSampler, _binding, _owned
from room_canonical_monitor import CanonicalMonitorTextureSampler


class MonitorScreenRenderer:
    def __init__(self, sampler, projector, black_cube, x, y, *, scene_sha256,
                 backend_sha256, context_sha256, allow_fixture=False):
        self._binding = _binding(scene_sha256, backend_sha256, context_sha256)
        if (allow_fixture is not True or type(sampler) not in (MonitorTextureSampler, CanonicalMonitorTextureSampler)
                or type(projector) is not MonitorProjector or sampler._binding != self._binding
                or (projector.scene_sha256, projector.backend_sha256) != self._binding[:2]):
            raise ValueError('explicit matching diagnostic screen components required')
        if (not isinstance(black_cube, np.ndarray) or black_cube.shape != (1024, 1024, 3)
                or black_cube.dtype not in (np.float16, np.float32)
                or not np.isfinite(black_cube).all() or np.any(black_cube < 0) or np.any(black_cube > 65504)
                or any(not isinstance(value, np.ndarray) or value.dtype != np.int32 for value in (x, y))
                or x.shape != (sampler._base.shape[0],) or y.shape != x.shape
                or np.any(x < 0) or np.any(x >= 1024) or np.any(y < 0) or np.any(y >= 1024)
                or np.unique(y.astype(np.int64) * 1024 + x).size != x.size
                or not np.array_equal(black_cube[y, x].astype(np.float32), sampler._base.astype(np.float32))):
            raise ValueError('matching black cube and unique response coordinates required')
        left, top, width, height = projector.sampling_region
        self._background = _owned(black_cube[top:top + height, left:left + width].astype(np.float16))
        included = (x >= left) & (x < left + width) & (y >= top) & (y < top + height)
        self._included = _owned(included)
        self._x, self._y = _owned(x[included] - left), _owned(y[included] - top)
        self._sampler, self._projector = sampler, projector

    def render(self, texture, *, scene_sha256, backend_sha256, context_sha256):
        if _binding(scene_sha256, backend_sha256, context_sha256) != self._binding:
            raise ValueError('screen room/time context changed')
        response = self._sampler.render(texture, scene_sha256=scene_sha256,
            backend_sha256=backend_sha256, context_sha256=context_sha256)
        # Match the scene's HalfFloat cube storage before spherical filtering.
        cube = self._background.copy()
        cube[self._y, self._x] = response[self._included].astype(np.float16)
        return self._projector.project_region(cube, scene_sha256=scene_sha256, backend_sha256=backend_sha256)
