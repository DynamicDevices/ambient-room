# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Explicit diagnostic negative-X cube projection, not production admission.

Reuses the independently measured one-hot-weight method of CubeStatusProjector,
without changing that qualified fixed-region implementation or its guards.
"""
import re
import numpy as np
from room_native_compositor import NativeProjection


class MonitorProjector:
    def __init__(self, weights, *, scene_sha256, backend_sha256, allow_fixture=False,
                 backend='rust', native_executable=None):
        if (allow_fixture is not True or any(type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value)
                for value in (scene_sha256, backend_sha256))
                or not isinstance(weights, np.ndarray) or weights.dtype != np.float32
                or weights.shape != (48, 74, 4) or not np.isfinite(weights).all()
                or np.any(weights < 0) or np.any(weights > 1)
                or not np.all(abs(weights.sum(axis=2) - 1) <= 4 * np.finfo(np.float32).eps)):
            raise ValueError('explicit source/backend-bound monitor projection fixture required')
        if backend not in ('python', 'rust') or backend == 'python' and native_executable is not None:
            raise ValueError('explicit Rust or Python reference projection required')
        self.scene_sha256, self.backend_sha256 = scene_sha256, backend_sha256
        lon = ((np.arange(468, 542, dtype=np.float32) + .5) / 1920 - .5) * np.float32(6.28318530718)
        lat = (.5 - (np.arange(530, 578, dtype=np.float32) + .5) / 1080) * np.float32(3.14159265359)
        dx = np.sin(lon)[None, :] * np.cos(lat)[:, None]
        dy = np.sin(lat)[:, None] * np.ones((1, 74), np.float32)
        dz = -np.cos(lon)[None, :] * np.cos(lat)[:, None]
        if np.any(dx >= 0) or np.any(abs(dx) < np.maximum(abs(dy), abs(dz))):
            raise ValueError('monitor region leaves measured negative-X face')
        x = np.floor((dz / abs(dx) + 1) * 512 - .5).astype(np.int32)
        y = np.floor((-dy / abs(dx) + 1) * 512 - .5).astype(np.int32)
        if np.any(x < 0) or np.any(y < 0) or np.any(x + 1 >= 1024) or np.any(y + 1 >= 1024):
            raise ValueError('monitor sampling leaves cube face')
        def owned(value):
            return np.frombuffer(value.tobytes(), dtype=value.dtype).reshape(value.shape)
        self._x, self._y = owned(x), owned(y)
        left, top = int(x.min()), int(y.min())
        self.sampling_region = (left, top, int(x.max()) + 2 - left, int(y.max()) + 2 - top)
        yy, xx = np.indices(x.shape)
        self._weights = tuple(owned(weights[yy, xx, ((y + oy) % 2) * 2 + (x + ox) % 2][:, :, None])
                              for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)))
        self._projection_weights = owned(np.stack(self._weights, axis=-1).reshape(-1, 4))
        self._native = NativeProjection(native_executable) if backend == 'rust' else None

    def project(self, cube, *, scene_sha256, backend_sha256):
        if (scene_sha256 != self.scene_sha256 or backend_sha256 != self.backend_sha256
                or not isinstance(cube, np.ndarray) or cube.shape != (1024, 1024, 3)
                or cube.dtype not in (np.float16, np.float32) or not np.isfinite(cube).all()
                or np.any(cube < 0) or np.any(cube > 65504)):
            raise ValueError('matching finite source/backend cube face required')
        return self._project(cube, self._x, self._y)

    def project_region(self, cube, *, scene_sha256, backend_sha256):
        left, top, width, height = self.sampling_region
        if (scene_sha256 != self.scene_sha256 or backend_sha256 != self.backend_sha256
                or not isinstance(cube, np.ndarray) or cube.shape != (height, width, 3)
                or cube.dtype not in (np.float16, np.float32) or not np.isfinite(cube).all()
                or np.any(cube < 0) or np.any(cube > 65504)):
            raise ValueError('matching finite measured cube footprint required')
        return self._project(cube, self._x - left, self._y - top)

    def _project(self, cube, x, y):
        if self._native is not None:
            samples = np.stack((cube[y, x], cube[y, x + 1], cube[y + 1, x], cube[y + 1, x + 1]),
                               axis=-2).astype(np.float32).reshape(-1, 4, 3)
            return self._native.project(samples, self._projection_weights).reshape(48, 74, 3)
        value = (cube[y, x] * self._weights[0] + cube[y, x + 1] * self._weights[1]
                 + cube[y + 1, x] * self._weights[2] + cube[y + 1, x + 1] * self._weights[3])
        return np.frombuffer(value.astype('<f4').tobytes(), dtype='<f4').reshape(48, 74, 3)

    def close(self):
        if self._native is not None:
            self._native.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
