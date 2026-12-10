# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Length-checked LZ4 blocks via the existing authenticated OS library.

No package installation, downloaded code or unbounded streaming decoder. The
caller must derive expected length from validated geometry and its own budget.
"""
import ctypes
from functools import lru_cache


@lru_cache(maxsize=1)
def _library():
    # Existing amd64 Ubuntu guest/runtime and Framework library path, not an
    # asset-supplied library name or a working-directory search.
    library = ctypes.CDLL('/usr/lib/x86_64-linux-gnu/liblz4.so.1')
    library.LZ4_compressBound.argtypes = [ctypes.c_int]
    library.LZ4_compressBound.restype = ctypes.c_int
    library.LZ4_compress_default.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    library.LZ4_compress_default.restype = ctypes.c_int
    library.LZ4_decompress_safe.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    library.LZ4_decompress_safe.restype = ctypes.c_int
    return library


def compress_block(data):
    if type(data) is not bytes or len(data) >= 2**31:
        raise ValueError('bytes fitting native signed-int API required')
    library = _library()
    capacity = library.LZ4_compressBound(len(data))
    if capacity <= 0:
        raise ValueError('unsupported LZ4 input length')
    output = ctypes.create_string_buffer(capacity)
    count = library.LZ4_compress_default(data, output, len(data), capacity)
    if count <= 0:
        raise ValueError('LZ4 compression failed')
    return output.raw[:count]


def decompress_block(data, expected_bytes):
    if (type(data) is not bytes or len(data) >= 2**31 or type(expected_bytes) is not int
            or not 0 <= expected_bytes < 2**31-1):
        raise ValueError('bounded native input/output lengths required')
    output = ctypes.create_string_buffer(expected_bytes+1)
    return decompress_into(data, output, expected_bytes).tobytes()


def decompress_into(data, output, expected_bytes):
    """Private reusable workspace; returned view expires on the next decode.

    This is not an immutable asset/cache API. The renderer consumes this view
    immediately and only returns a separate immutable display result.
    """
    if (type(data) is not bytes or len(data) >= 2**31 or type(expected_bytes) is not int
            or not 0 <= expected_bytes < 2**31-1 or not isinstance(output, ctypes.Array)
            or getattr(output, '_type_', None) is not ctypes.c_char or len(output) < expected_bytes+1):
        raise ValueError('bounded native input/output workspace required')
    count = _library().LZ4_decompress_safe(data, output, len(data), expected_bytes+1)
    if count != expected_bytes:
        raise ValueError('invalid/truncated/trailing LZ4 block or wrong expansion length')
    return memoryview(output).cast('B')[:count].toreadonly()
