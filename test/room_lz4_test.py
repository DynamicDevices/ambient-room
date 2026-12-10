# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
from pathlib import Path
import ctypes
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts/guest'))
from room_lz4 import compress_block, decompress_block, decompress_into


class Lz4Test(unittest.TestCase):
    def test_exact_roundtrip_including_zero_and_binary_data(self):
        for data in (b'', b'\0'*10000, bytes(range(256))*1000, b'original ambient room'):
            self.assertEqual(decompress_block(compress_block(data), len(data)), data)

    def test_wrong_expansion_truncated_trailing_and_concatenated_blocks_refused(self):
        data = bytes(range(256))*100
        packed = compress_block(data)
        for payload, expected in ((packed, len(data)-1), (packed, len(data)+1), (packed[:-1], len(data)),
                                  (packed+b'trailing', len(data)), (packed+compress_block(data), len(data)),
                                  (b'bad', len(data)), (b'', 0)):
            with self.subTest(payload=len(payload), expected=expected), self.assertRaises(ValueError):
                decompress_block(payload, expected)

    def test_native_lengths_and_types_are_checked_before_allocation(self):
        for expected in (-1, True, 2**31-1, 1.0):
            with self.assertRaises(ValueError):
                decompress_block(b'bad', expected)
        with self.assertRaises(ValueError):
            compress_block(bytearray(b'bad'))

    def test_private_workspace_reuse_and_read_only_transient_view(self):
        output = ctypes.create_string_buffer(1025)
        first = b'a'*1024
        view = decompress_into(compress_block(first), output, len(first))
        self.assertTrue(view.readonly)
        self.assertEqual(bytes(view), first)
        with self.assertRaises(TypeError):
            view[0] = 0
        second = b'b'*512
        self.assertEqual(bytes(decompress_into(compress_block(second), output, len(second))), second)
        self.assertEqual(bytes(view[:512]), second)
        with self.assertRaises(ValueError):
            decompress_into(compress_block(first), ctypes.create_string_buffer(100), len(first))
