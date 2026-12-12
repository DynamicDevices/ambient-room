# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import hashlib
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).parent / 'guest'))
from room_monitor_mips import monitor_mip_bytes


class CanonicalMonitorMipTests(unittest.TestCase):
    def test_linear_light_and_complete_odd_chain(self):
        rgba = np.full((2, 2, 4), 255, np.uint8)
        rgba[:, 0, :3] = 0
        np.testing.assert_array_equal(monitor_mip_bytes(rgba)[1], [[[188, 188, 188, 255]]])
        self.assertEqual([level.shape[:2] for level in monitor_mip_bytes(np.full((3, 5, 4), 255, np.uint8))],
                         [(3, 5), (1, 2), (1, 1)])

    def test_invalid_or_nonopaque_input_rejected(self):
        for rgba in (np.zeros((2, 2, 4), np.uint8), np.ones((2, 2, 4)),
                     np.zeros((2, 2, 3), np.uint8), np.zeros((0, 2, 4), np.uint8)):
            with self.assertRaises(ValueError):
                monitor_mip_bytes(rgba)

    def test_all_browser_reference_bytes_match_independent_python_at_full_extent(self):
        root = Path(__file__).resolve().parents[1]
        for width, height in ((5, 3), (640, 360)):
            y, x, c = np.ogrid[:height, :width, :3]
            rgba = np.full((height, width, 4), 255, np.uint8)
            rgba[:, :, :3] = ((x * 73 + y * 151 + c * 47 + (x * y) % 251) % 256).astype(np.uint8)
            levels = monitor_mip_bytes(rgba)
            expected = hashlib.sha256(b''.join(level.tobytes() for level in levels)).hexdigest()
            javascript = '''
import {monitorMipBytes} from './public/room-monitor-mips.js';
import {createHash} from 'node:crypto';
const parts=[];for await(const chunk of process.stdin)parts.push(chunk);
const levels=monitorMipBytes(new Uint8Array(Buffer.concat(parts)),Number(process.argv[1]),Number(process.argv[2]));
const hash=createHash('sha256');for(const level of levels)hash.update(level.data);
process.stdout.write(hash.digest('hex'));
'''
            result = subprocess.run(['node', '--input-type=module', '-e', javascript, str(width), str(height)],
                                    cwd=root, input=rgba.tobytes(), capture_output=True, timeout=30, check=True)
            self.assertEqual(result.stdout.decode(), expected)


if __name__ == '__main__':
    unittest.main()
