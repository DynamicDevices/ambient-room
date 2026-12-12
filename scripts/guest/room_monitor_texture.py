# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Bounded measured screen filtering; fixture-only until room qualification.

No files, clocks, network, player metadata or production entrypoints are read.
The caller supplies the actual 640x360 player artwork and exact capture context.
"""
import re
from functools import lru_cache
import numpy as np
from room_native_compositor import NativeMonitorTexture


def _owned(value):
    return np.frombuffer(value.tobytes(), dtype=value.dtype).reshape(value.shape)


def _binding(scene_sha256, backend_sha256, context_sha256):
    values = scene_sha256, backend_sha256, context_sha256
    if any(type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value) for value in values):
        raise ValueError('exact source/backend/context digests required')
    return values


def _encoded_indices(image):
    # The monitor mip storage uses 1/2.4, not the room display's .41666.
    encoded = np.where(image <= .0031308, image * 12.92,
                       1.055 * image ** (1 / 2.4) - .055)
    return np.rint(encoded * 255).astype(np.int64)


@lru_cache(maxsize=2)
def _mip_thresholds(precision):
    """Exact reference byte-transition bits, separately for float32/float64.

    This is derived from the existing NumPy conversion on the build host, not
    from Rust powf or a fitted gamma curve. Positive IEEE floats sort by bits.
    Keep the qualification when changing NumPy/target math implementations.
    """
    if precision not in (4, 8):
        raise ValueError('float32 or float64 mip storage required')
    floating, integer = (np.float32, np.uint32) if precision == 4 else (np.float64, np.uint64)
    low = np.zeros(255, integer)
    high = np.full(255, np.array(1, floating).view(integer), integer)
    targets = np.arange(1, 256)
    while np.any(low < high):
        middle = low + (high - low) // 2
        above = _encoded_indices(middle.view(floating)) >= targets
        high = np.where(above, middle, high)
        low = np.where(above, low, middle + 1)
    if (not np.all(_encoded_indices(low.view(floating)) == targets)
            or not np.all(_encoded_indices((low - 1).view(floating)) == targets - 1)
            or not np.all(low[1:] > low[:-1])):
        raise ValueError('reference monitor transfer boundaries are inconsistent')
    return _owned(low.astype(np.uint64))


class MonitorTextureSampler:
    def __init__(self, u, v, lod, base, coefficient, transfer, *, scene_sha256,
                 backend_sha256, context_sha256, allow_fixture=False,
                 backend='rust', native_executable=None):
        self._binding = _binding(scene_sha256, backend_sha256, context_sha256)
        if allow_fixture is not True:
            raise ValueError('monitor texture sampler is an explicit diagnostic fixture only')
        if backend not in ('python', 'rust') or backend == 'python' and native_executable is not None:
            raise ValueError('explicit Rust or Python reference monitor filtering required')
        arrays = (u, v, lod, base, coefficient, transfer)
        if any(not isinstance(value, np.ndarray) or value.dtype not in (np.float32, np.float64)
               or not np.isfinite(value).all() for value in arrays):
            raise ValueError('finite floating-point sampling arrays required')
        if (u.ndim != 1 or not 1 <= u.size <= 1024 * 1024 or v.shape != u.shape
                or lod.shape != u.shape or base.shape != (u.size, 3)
                or coefficient.shape != base.shape or transfer.shape != (256,)
                or np.any(u < 0) or np.any(u > 1) or np.any(v < 0) or np.any(v > 1)
                or np.any(lod < 2) or np.any(lod >= 3)
                or np.any(base < 0) or np.any(base > 65504)
                or transfer[0] != 0 or transfer[-1] != 1 or not np.all(np.diff(transfer) > 0)):
            raise ValueError('bounded measured mip2/3 screen response required')
        self._base, self._coefficient, self._transfer = map(_owned, (base, coefficient, transfer))
        self._blend = _owned((lod - 2)[:, None])
        # Match the measured browser CanvasTexture vertical orientation. Precompute
        # the two bilinear gathers once rather than rebuilding them per video frame.
        self._gathers = tuple(self._gather(u, 1 - v, w, h) for w, h in ((160, 90), (80, 45)))
        self._native = (NativeMonitorTexture(native_executable, self._transfer, _mip_thresholds(transfer.dtype.itemsize),
            self._base, self._coefficient, self._blend, 1 - self._blend, self._gathers)
            if backend == 'rust' else None)

    @staticmethod
    def _gather(u, v, w, h):
        x, y = np.clip(u * w - .5, 0, w - 1), np.clip(v * h - .5, 0, h - 1)
        x0, y0 = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
        return tuple(map(_owned, (x0, y0, np.minimum(x0 + 1, w - 1),
                                 np.minimum(y0 + 1, h - 1), (x - x0)[:, None], (y - y0)[:, None])))

    @staticmethod
    def _sample(image, gather):
        x0, y0, x1, y1, ax, ay = gather
        return ((image[y0, x0] * (1 - ax) + image[y0, x1] * ax) * (1 - ay)
                + (image[y1, x0] * (1 - ax) + image[y1, x1] * ax) * ay)

    def render(self, texture, *, scene_sha256, backend_sha256, context_sha256):
        if _binding(scene_sha256, backend_sha256, context_sha256) != self._binding:
            raise ValueError('monitor sampling context changed')
        if not isinstance(texture, np.ndarray) or texture.dtype != np.uint8 or texture.shape != (360, 640, 3):
            raise ValueError('actual 640x360 RGB byte artwork required')
        if self._native is not None:
            return self._native.render(texture)
        image = self._transfer[texture]
        sampled = []
        for level in range(1, 4):
            h, w, _ = image.shape
            image = image.reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
            # Browser sRGB mip storage rounds encoded bytes, then sampling
            # decodes through the independently measured upload transfer strip.
            image = self._transfer[_encoded_indices(image)]
            if level >= 2:
                sampled.append(self._sample(image, self._gathers[level - 2]))
        filtered = sampled[0] * (1 - self._blend) + sampled[1] * self._blend
        predicted = (self._base + self._coefficient * filtered).astype(np.float32)
        if not np.isfinite(predicted).all() or np.any(predicted < 0) or np.any(predicted > 65504):
            raise ValueError('invalid monitor radiance; do not clip a failed reconstruction')
        return _owned(predicted)

    def close(self):
        if self._native is not None:
            self._native.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
