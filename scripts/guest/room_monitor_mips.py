# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Canonical opaque sRGB byte mip chain shared with the browser specification.

No device, file, network or native-worker access. Shader upload decoding remains
a separately measured operation, not part of canonical mip generation.
"""
import numpy as np

_encoded = np.arange(256, dtype=np.float64) / 255
DECODE = np.where(_encoded <= .04045, _encoded / 12.92, ((_encoded + .055) / 1.055) ** 2.4)
DECODE.flags.writeable = False


def monitor_mip_bytes(rgba):
    if (not isinstance(rgba, np.ndarray) or rgba.dtype != np.uint8 or rgba.ndim != 3
            or rgba.shape[2] != 4 or not 1 <= rgba.shape[0] <= 360
            or not 1 <= rgba.shape[1] <= 640 or not np.all(rgba[:, :, 3] == 255)):
        raise ValueError('bounded opaque RGBA monitor pixels required')
    levels = [rgba.copy()]
    while levels[-1].shape[:2] != (1, 1):
        previous = levels[-1]
        height, width, _ = previous.shape
        nh, nw = max(1, height // 2), max(1, width // 2)
        sx, sy = (np.arange(nw) + .5) * width / nw - .5, (np.arange(nh) + .5) * height / nh - .5
        x0, y0 = np.floor(sx).astype(int), np.floor(sy).astype(int)
        x1, y1 = np.minimum(x0 + 1, width - 1), np.minimum(y0 + 1, height - 1)
        ax, ay = (sx - x0)[None, :, None], (sy - y0)[:, None, None]
        linear = DECODE[previous[:, :, :3]]
        a, b = linear[y0[:, None], x0], linear[y0[:, None], x1]
        d, e = linear[y1[:, None], x0], linear[y1[:, None], x1]
        filtered = (a * (1 - ax) + b * ax) * (1 - ay) + (d * (1 - ax) + e * ax) * ay
        encoded = np.where(filtered <= .0031308, filtered * 12.92,
                           1.055 * filtered ** (1 / 2.4) - .055)
        result = np.full((nh, nw, 4), 255, np.uint8)
        result[:, :, :3] = np.rint(encoded * 255).astype(np.uint8)
        levels.append(result)
    return tuple(levels)
