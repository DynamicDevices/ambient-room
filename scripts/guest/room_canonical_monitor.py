# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Explicit canonical monitor filtering; fixture-only, not production admission."""
from pathlib import Path
import struct
import subprocess

import numpy as np
from room_monitor_mips import DECODE, monitor_mip_bytes
from room_monitor_texture import MonitorTextureSampler, _binding, _owned, _mip_thresholds
from room_native_compositor import NativeCompositor


class NativeCanonicalMonitor(NativeCompositor):
    _argument='--diagnostic-canonical-monitor-stdio'
    _magic=b'ARMTX002'

    def __init__(self, executable, transfer, base, coefficient, blend, gathers):
        if executable is None or not Path(executable).is_absolute():
            raise ValueError('explicit absolute canonical native executable required')
        self.count = len(base)
        self.process = subprocess.Popen([str(executable), self._argument],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0)
        try:
            self._write(self._magic + struct.pack('<IB', self.count, 8))
            self._write(transfer.astype('<f8').tobytes())
            self._write(DECODE.astype('<f8').tobytes())
            self._write(_mip_thresholds(8).astype('<u8').tobytes())
            for value in (base, coefficient, blend, 1 - blend):
                self._write(value.astype('<f8').tobytes())
            for gather, width in zip(gathers, (160, 80)):
                x0, y0, x1, y1, ax, ay = gather
                indices = np.stack((y0 * width + x0, y0 * width + x1, y1 * width + x0, y1 * width + x1), axis=-1)
                self._write(indices.astype('<u4').tobytes())
                self._write(np.concatenate((ax, ay), axis=1).astype('<f8').tobytes())
            if self._read(8) != b'ARMTXRDY':
                raise ValueError('canonical native monitor initialization failed')
        except BaseException:
            self.close()
            raise

    def render(self, texture):
        if not isinstance(texture, np.ndarray) or texture.dtype != np.uint8 or texture.shape != (360, 640, 3):
            raise ValueError('actual640x360 RGB byte artwork required')
        try:
            self._write(texture.tobytes())
            return np.frombuffer(bytes(self._read(self.count * 12)), dtype='<f4').reshape(self.count, 3)
        except BaseException:
            self.close()
            raise


class NativeDynamicCanonicalMonitor(NativeCanonicalMonitor):
    """Low-level diagnostic only; not admitted by the room/player loader."""
    _argument='--diagnostic-dynamic-monitor-stdio'
    _magic=b'ARMTX003'

    def render(self,texture,*,base,coefficient):
        if (not isinstance(texture,np.ndarray) or texture.dtype!=np.uint8
                or texture.shape!=(360,640,3)
                or any(not isinstance(value,np.ndarray) or value.shape!=(self.count,3)
                    or value.dtype not in (np.float32,np.float64) or not np.isfinite(value).all()
                    for value in (base,coefficient))
                or np.any(base<0) or np.any(base>65504)):
            raise ValueError('exact finite dynamic monitor artwork and linear response required')
        try:
            self._write(b'\x01'+base.astype('<f8').tobytes()+coefficient.astype('<f8').tobytes()+texture.tobytes())
            return np.frombuffer(bytes(self._read(self.count*12)),dtype='<f4').reshape(self.count,3)
        except BaseException:
            self.close()
            raise


class CanonicalMonitorTextureSampler(MonitorTextureSampler):
    def __init__(self, *args, backend='rust', native_executable=None, **kwargs):
        if backend not in ('python', 'rust') or backend == 'python' and native_executable is not None:
            raise ValueError('explicit canonical Rust or Python reference required')
        super().__init__(*args, backend='python', **kwargs)
        if backend == 'rust':
            self._native = NativeCanonicalMonitor(native_executable, self._transfer,
                self._base, self._coefficient, self._blend, self._gathers)

    def render(self, texture, *, scene_sha256, backend_sha256, context_sha256):
        if _binding(scene_sha256, backend_sha256, context_sha256) != self._binding:
            raise ValueError('canonical monitor sampling context changed')
        if not isinstance(texture, np.ndarray) or texture.dtype != np.uint8 or texture.shape != (360, 640, 3):
            raise ValueError('actual640x360 RGB byte artwork required')
        if self._native is not None:
            return self._native.render(texture)
        rgba = np.full((360, 640, 4), 255, np.uint8)
        rgba[:, :, :3] = texture
        mips = monitor_mip_bytes(rgba)
        samples = [self._sample(self._transfer[mips[level][:, :, :3]], gather)
                   for level, gather in zip((2, 3), self._gathers)]
        filtered = samples[0] * (1 - self._blend) + samples[1] * self._blend
        predicted = (self._base + self._coefficient * filtered).astype(np.float32)
        if not np.isfinite(predicted).all() or np.any(predicted < 0) or np.any(predicted > 65504):
            raise ValueError('invalid canonical monitor radiance')
        return _owned(predicted)
