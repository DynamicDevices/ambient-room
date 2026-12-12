#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Private diagnostic pipe adapter; not a production asset admission boundary."""
import math
import os
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import time

import numpy as np
from room_compositor import LinearSparseCompositor, LinearSprite, RadiancePatch, display_rgb


def create_compositor(background, exposure=1.05, *, backend='rust', executable=None):
    """Rust by default; Python is an explicit offline reference, never fallback.

    The deployment caller supplies the approved executable, not PATH lookup or
    an environment-selected command. Asset admission remains with the loader.
    Rust callers own close(), including failures in their downstream writer.
    """
    if backend == 'python':
        if executable is not None:
            raise ValueError('Python reference cannot specify a Rust executable')
        return LinearSparseCompositor(background, exposure)
    if backend != 'rust':
        raise ValueError('unsupported compositor backend')
    if executable is None or not Path(executable).is_absolute():
        raise ValueError('explicit absolute Rust compositor executable required')
    return NativeCompositor(executable, background, exposure)


class NativeCompositor:
    def __init__(self, executable, background, exposure=1.05):
        # Reuse reference validation, including output bounds and finite light.
        validated = LinearSparseCompositor(background, exposure)
        self.width, self.height = validated.width, validated.height
        self.background_sha256 = validated.background_sha256
        self.token = bytes.fromhex(self.background_sha256)
        self.process = subprocess.Popen([str(executable), '--diagnostic-stdio'],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0)
        try:
            self._write(b'ARSPRS01' + struct.pack('<IId', self.width, self.height, exposure)
                        + self.token)
            self._write(validated.base.astype('<f4', copy=False).tobytes())
            if self._read(8) != b'ARREADY1':
                raise ValueError('native compositor initialization failed')
        except BaseException:
            self.close()
            raise

    def _write(self, data):
        view = memoryview(data)
        while view:
            count = self.process.stdin.write(view)
            if not count:
                raise ValueError('native compositor pipe closed')
            view = view[count:]

    def _read(self, size):
        data = bytearray(size)
        view = memoryview(data)
        while view:
            count = self.process.stdout.readinto(view)
            if not count:
                raise ValueError('native compositor rejected diagnostic request')
            view = view[count:]
        return data

    def render(self, sprites, seconds):
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError('finite frame time required')
        sprites = tuple(sprites)
        # Assemble before writing so local type errors cannot desynchronise IPC.
        payload = bytearray(struct.pack('<I', len(sprites)))
        for layer in sprites:
            if not isinstance(layer, (LinearSprite, RadiancePatch)):
                raise ValueError('validated linear layer required')
            frame = layer.frames[int(seconds * layer.fps) % len(layer.frames)]
            h, w, _ = frame.shape
            radiance = isinstance(layer, RadiancePatch)
            token = bytes.fromhex(layer.background_sha256) if radiance else self.token
            tint = np.ones(3, dtype=np.float32)
            if not radiance and layer.tint:
                tint = np.array([int(layer.tint[i:i+2], 16) / 255 for i in (1, 3, 5)], dtype=np.float32)
                tint = np.where(tint <= .04045, tint / 12.92, ((tint + .055) / 1.055) ** 2.4)
            payload.extend(struct.pack('<BiIII', int(radiance), layer.x, layer.y, w, h))
            payload.extend(token)
            payload.extend(tint.astype('<f4', copy=False).tobytes())
            payload.extend(frame.astype('<f4', copy=False).tobytes())
        self._write(payload)
        return np.frombuffer(self._read(self.width * self.height * 3), dtype=np.uint8).reshape(
            self.height, self.width, 3)

    def close(self):
        if getattr(self, 'process', None) is not None:
            if self.process.stdin:
                self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.close()


@dataclass(frozen=True)
class CompressedMotionCorrection:
    x: int
    y: int
    width: int
    height: int
    weight: float
    data: bytes


class NativeMotionBands(NativeCompositor):
    """Persistent ordered f64 band kernel; caller retains asset admission.

    Corrections are streamed while a single decoder workspace is borrowed.
    No background, stale state or previous phase is cached by the Rust child.
    Parent asset failures abort the private band at a known record boundary.
    Transport/commit failures close the child; there is no implicit restart.
    """
    def __init__(self, executable, exposure, *, reference=False, shared=True):
        if (executable is None or not Path(executable).is_absolute()
                or type(exposure) not in (int, float) or not math.isfinite(exposure)
                or not 0 < exposure < np.finfo(np.float32).max / 65504):
            raise ValueError('explicit Rust executable and finite exposure required')
        self._reference_mode = reference
        self._shared_fd = None
        self._shared_active = False
        self._shared_written = self._shared_read = self._shared_result = 0
        self._shared_pending = bytearray()
        flag = '--diagnostic-reference-stdio' if reference else '--diagnostic-band-stdio'
        args, inherited = [str(executable), flag], ()
        if shared:
            self._shared_fd = os.memfd_create('ambient-band', os.MFD_CLOEXEC)
            try:
                os.ftruncate(self._shared_fd, 48*1024*1024)
            except BaseException:
                os.close(self._shared_fd)
                self._shared_fd = None
                raise
            flag = '--diagnostic-reference-shared-stdio' if reference else '--diagnostic-band-shared-stdio'
            args = [str(executable), flag, str(self._shared_fd)]
            inherited = (self._shared_fd,)
        try:
            self.process = subprocess.Popen(args,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0, pass_fds=inherited)
        except BaseException:
            if self._shared_fd is not None:
                os.close(self._shared_fd)
                self._shared_fd = None
            raise
        try:
            self._write((b'ARREF001' if reference else b'ARBAND01') + struct.pack('<d', exposure))
            if self._read(8) != (b'ARRREADY' if reference else b'ARBREADY'):
                raise ValueError('native motion initialization failed')
            self._shared_active = shared
        except BaseException:
            self.close()
            raise

    def _write(self, data):
        if not self._shared_active:
            return super()._write(data)
        if self._shared_result:
            raise ValueError('unread shared response')
        if self._shared_written + len(data) > 48*1024*1024:
            raise ValueError('shared request exceeds band bound')
        if self._reference_mode:
            view = memoryview(data).cast('B')
            while len(view):
                written = os.pwrite(self._shared_fd, view, self._shared_written)
                if written <= 0:
                    raise ValueError('incomplete shared request')
                self._shared_written += written
                view = view[written:]
            return
        # Snapshot borrowed correction workspaces before their generator resumes,
        # then submit one bounded request instead of a syscall per small field.
        self._shared_pending.extend(memoryview(data).cast('B'))
        self._shared_written += len(data)

    def _read(self, length):
        if not self._shared_active:
            return super()._read(length)
        if not self._shared_result:
            view = memoryview(self._shared_pending)
            position = 0
            try:
                while len(view):
                    written = os.pwrite(self._shared_fd, view, position)
                    if written <= 0:
                        raise ValueError('incomplete shared request')
                    position += written
                    view = view[written:]
            finally:
                view.release()
            self._shared_pending.clear()
            super()._write(struct.pack('<I', self._shared_written))
            self._shared_result = struct.unpack('<I', super()._read(4))[0]
            self._shared_read = 0
            if not 0 < self._shared_result <= 32*1920*3*8:
                raise ValueError('invalid shared result length')
        if length > self._shared_result - self._shared_read:
            raise ValueError('incomplete shared result')
        result = os.pread(self._shared_fd, length, self._shared_read)
        if len(result) != length:
            raise ValueError('short shared result')
        self._shared_read += length
        if self._shared_read == self._shared_result:
            self._shared_written = self._shared_read = self._shared_result = 0
        return result

    def close(self):
        super().close()
        if self._shared_fd is not None:
            os.close(self._shared_fd)
            self._shared_fd = None

    def render_band(self, baseline, display, count, corrections):
        return self._request(baseline, display, count, corrections, operation=2)

    def _request(self, baseline, display, count, corrections, *, operation):
        if (not isinstance(baseline, np.ndarray) or baseline.dtype != np.float64
                or baseline.ndim != 3 or baseline.shape[-1] != 3
                or not 0 < baseline.shape[0] <= 32 or not 0 < baseline.shape[1] <= 1920
                or not isinstance(display, np.ndarray) or display.dtype != np.uint8
                or display.shape != baseline.shape or type(count) is not int or not 0 <= count <= 28):
            raise ValueError('bounded motion band and correction count required')
        height, width, _ = baseline.shape
        boundary = False
        try:
            self._write(struct.pack('<III', width, height, count))
            # Pipe writes consume each view synchronously before the generator
            # can reuse its decompression workspace. Keep already contiguous
            # arrays as views; only cropped/strided inputs need packing. This
            # preserves the exact little-endian wire bytes without allocating
            # an additional bytes object for every baseline and correction.
            self._write(memoryview(np.ascontiguousarray(baseline, dtype='<f8')).cast('B'))
            self._write(memoryview(np.ascontiguousarray(display)).cast('B'))
            boundary = True
            sent = 0
            for correction in corrections:
                if type(correction) is CompressedMotionCorrection:
                    x, y, w, h = correction.x, correction.y, correction.width, correction.height
                    weight, data = correction.weight, correction.data
                    if (sent >= count or any(type(value) is not int for value in (x, y, w, h))
                            or not 0 <= x < width or not 0 <= y < height
                            or not 0 < w <= width-x or not 0 < h <= height-y
                            or type(weight) not in (int, float) or not math.isfinite(weight)
                            or type(data) is not bytes
                            or not 0 < len(data) <= w*h*3*8+(w*h*3*8)//255+16):
                        raise ValueError('bounded compressed motion correction required')
                    boundary = False
                    self._write(b'\5' + struct.pack('<IIIIdI', x, y, w, h, weight, len(data)))
                    self._write(data)
                    boundary = True
                    sent += 1
                    continue
                x, y, weight, pixels = correction
                if (sent >= count or not isinstance(pixels, np.ndarray)
                        or pixels.dtype not in ((np.float32, np.float64) if self._reference_mode else (np.float64,))
                        or pixels.ndim != 3 or pixels.shape[-1] != 3
                        or type(x) is not int or type(y) is not int
                        or not 0 <= x < width or not 0 <= y < height
                        or not 0 < pixels.shape[0] <= height - y
                        or not 0 < pixels.shape[1] <= width - x
                        or type(weight) not in (int, float) or not math.isfinite(weight)):
                    raise ValueError('bounded ordered motion correction required')
                h, w, _ = pixels.shape
                single = pixels.dtype == np.float32
                data = memoryview(np.ascontiguousarray(
                    pixels, dtype='<f4' if single else '<f8')).cast('B')
                boundary = False
                self._write((b'\4' if single else b'\1') + struct.pack('<IIIId', x, y, w, h, weight))
                self._write(data)
                boundary = True
                sent += 1
            if sent != count:
                raise ValueError('motion correction count mismatch')
            boundary = False
            self._write(bytes([operation]))
            if self._reference_mode and operation == 2:
                return np.frombuffer(self._read(width * height * 3 * 8), dtype='<f8').reshape(baseline.shape)
            changed, = struct.unpack('<I', self._read(4))
            if changed > width * height:
                raise ValueError('invalid native changed-pixel count')
            image = np.frombuffer(self._read(width * height * 3), dtype=np.uint8).reshape(baseline.shape)
            return image, changed
        except BaseException as error:
            if boundary and isinstance(error, Exception):
                try:
                    self._write(b'\0')
                    if self._read(8) != b'ARBRESET':
                        raise ValueError('native motion abort failed')
                except BaseException:
                    self.close()
            else:
                self.close()
            raise


class NativeReferenceBands(NativeMotionBands):
    """Native f64 accumulation and display; parent retains rebase/commit gates."""
    def __init__(self, executable, exposure, *, shared=True):
        super().__init__(executable, exposure, reference=True, shared=shared)
        self.timing = dict(accumulate_seconds=0., display_seconds=0., accumulate_calls=0, display_calls=0)

    def accumulate(self, baseline, count, corrections):
        started = time.monotonic()
        result = self._request(baseline, np.zeros(baseline.shape, np.uint8), count,
                               corrections, operation=2)
        self.timing['accumulate_seconds'] += time.monotonic() - started
        self.timing['accumulate_calls'] += 1
        return result

    def display(self, linear):
        started = time.monotonic()
        image, changed = self._request(linear, np.zeros(linear.shape, np.uint8), 0,
                                       [], operation=3)
        if changed != linear.shape[0] * linear.shape[1]:
            self.close()
            raise ValueError('incomplete native display transform')
        self.timing['display_seconds'] += time.monotonic() - started
        self.timing['display_calls'] += 1
        return image


class DisplayTransform:
    """Explicit native display conversion, shared by diagnostic screen writers."""
    def __init__(self, exposure=1.05, *, backend='rust', native_executable=None):
        if (backend not in ('python', 'rust') or backend == 'python' and native_executable is not None
                or type(exposure) not in (int, float) or not math.isfinite(exposure)
                or not 0 < exposure < np.finfo(np.float32).max / 65504):
            raise ValueError('explicit display backend and bounded exposure required')
        self.exposure = exposure
        self._native = NativeReferenceBands(native_executable, exposure) if backend == 'rust' else None

    def display(self, linear):
        if (not isinstance(linear, np.ndarray) or linear.dtype not in (np.float16, np.float32)
                or linear.ndim != 3 or linear.shape[-1] != 3
                or not 0 < linear.shape[0] <= 1080 or not 0 < linear.shape[1] <= 1920
                or not np.isfinite(linear).all() or np.any(linear < 0)):
            raise ValueError('finite bounded linear RGB region required')
        if self._native is None:
            return display_rgb(linear, self.exposure)
        parts = [self._native.display(linear[y:y+32].astype(np.float64, copy=False)).tobytes()
                 for y in range(0, linear.shape[0], 32)]
        return np.frombuffer(b''.join(parts), dtype=np.uint8).reshape(linear.shape)

    def close(self):
        if self._native is not None:
            self._native.close()

    def __enter__(self):return self

    def __exit__(self, *_):self.close()


class NativeProjection(NativeCompositor):
    """Measured-weight linear projection only; no camera/asset/state admission."""
    def __init__(self, executable):
        if executable is None or not Path(executable).is_absolute():
            raise ValueError('explicit absolute native projection executable required')
        self.process = subprocess.Popen([str(executable), '--diagnostic-project-stdio'],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0)
        try:
            self._write(b'ARPRJ001')
            if self._read(8) != b'ARPREADY':
                raise ValueError('native projection initialization failed')
        except BaseException:
            self.close()
            raise


    def project(self, samples, weights):
        if (not isinstance(samples, np.ndarray) or samples.dtype != np.float32
                or samples.ndim != 3 or samples.shape[1:] != (4, 3)
                or not 0 < samples.shape[0] <= 1920 * 1080
                or not isinstance(weights, np.ndarray) or weights.dtype != np.float32
                or weights.shape != samples.shape[:2]):
            raise ValueError('bounded float32 measured projection arrays required')
        count = samples.shape[0]
        try:
            self._write(struct.pack('<I', count))
            self._write(samples.astype('<f4', copy=False).tobytes())
            self._write(weights.astype('<f4', copy=False).tobytes())
            return np.frombuffer(bytes(self._read(count * 12)), dtype='<f4').reshape(count, 3)
        except BaseException:
            self.close()
            raise


class NativeMonitorTexture(NativeCompositor):
    """Persistent measured mip/filter kernel; parent owns context admission."""
    def __init__(self, executable, transfer, thresholds, base, coefficient, blend, inverse_blend, gathers):
        if executable is None or not Path(executable).is_absolute():
            raise ValueError('explicit absolute native monitor executable required')
        self.count = len(base)
        self.process = subprocess.Popen([str(executable), '--diagnostic-monitor-stdio'],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0)
        try:
            self._write(b'ARMTX001' + struct.pack('<IB', self.count, transfer.dtype.itemsize))
            self._write(transfer.astype('<f8').tobytes())
            self._write(thresholds.astype('<u8').tobytes())
            for value in (base, coefficient, blend, inverse_blend):
                self._write(value.astype('<f8').tobytes())
            for gather, width in zip(gathers, (160, 80)):
                x0, y0, x1, y1, ax, ay = gather
                indices = np.stack((y0 * width + x0, y0 * width + x1,
                                    y1 * width + x0, y1 * width + x1), axis=-1)
                self._write(indices.astype('<u4').tobytes())
                self._write(np.concatenate((ax, ay), axis=1).astype('<f8').tobytes())
            if self._read(8) != b'ARMTXRDY':
                raise ValueError('native monitor initialization failed')
        except BaseException:
            self.close()
            raise

    def render(self, texture):
        if not isinstance(texture, np.ndarray) or texture.dtype != np.uint8 or texture.shape != (360, 640, 3):
            raise ValueError('actual 640x360 RGB byte artwork required')
        try:
            self._write(texture.tobytes())
            return np.frombuffer(bytes(self._read(self.count * 12)), dtype='<f4').reshape(self.count, 3)
        except BaseException:
            self.close()
            raise
