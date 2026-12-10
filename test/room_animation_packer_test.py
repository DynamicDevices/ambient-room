# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib

import numpy as np


class AnimationPackerTest(unittest.TestCase):
    script = Path(__file__).resolve().parents[1]/'scripts/pack-room-animation-frame.py'

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.manifest = {'schema': 1, 'synthetic_fixture': True, 'width': 1920, 'height': 1080,
                         'frames': 320, 'background': None}
        self.frame = np.ones((1080, 1920, 4), dtype='<f2')

    def run_pack(self, index, raw=None, success=True):
        (self.root/'capture.json').write_text(json.dumps(self.manifest))
        result = subprocess.run([sys.executable, str(self.script), str(self.root), str(index)],
                                input=self.frame.tobytes() if raw is None else raw,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        if not success:
            self.assertNotEqual(result.returncode, 0)
            return
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])
        return json.loads(result.stdout)

    def test_signed_edge_tiles_roundtrip_and_identical_write_reconciliation(self):
        self.manifest['background'] = self.run_pack('background')
        self.assertEqual(self.manifest['background'], self.run_pack('background'))
        self.frame[0, 0, :3] = .25
        self.frame[-1, -1, :3] = 2
        result = self.run_pack(0)
        metadata = json.loads((self.root/'frame-0.json').read_text())
        self.assertEqual(metadata['tiles'], [[0, 0, 64, 64], [1856, 1024, 64, 56]])
        raw = zlib.decompress((self.root/'frame-0.zlib').read_bytes())
        reconstructed = np.ones((1080, 1920, 3), dtype='<f4')
        offset = 0
        for x, y, w, h in metadata['tiles']:
            tile = np.frombuffer(raw, dtype='<f4', offset=offset, count=w*h*3).reshape(h, w, 3)
            reconstructed[y:y+h, x:x+w] += tile
            offset += w*h*12
        np.testing.assert_array_equal(reconstructed, self.frame[:, :, :3].astype('<f4'))
        self.assertEqual(result['reference_sha256'], hashlib.sha256(reconstructed.tobytes()).hexdigest())
        self.assertEqual(result, self.run_pack(0))
        self.frame[0, 0, 0] = .5
        self.run_pack(0, success=False)

    def test_rejects_nonopaque_nonfinite_negative_or_wrong_length_input(self):
        for location, value in (((0, 0, 3), .5), ((0, 0, 0), np.nan), ((0, 0, 0), -1)):
            self.frame[location] = value
            self.run_pack('background', success=False)
            self.frame[location] = 1
        self.run_pack('background', raw=b'bad', success=False)

    def test_wrong_fixture_and_changed_background_are_refused(self):
        self.manifest['synthetic_fixture'] = False
        self.run_pack('background', success=False)
        self.manifest['synthetic_fixture'] = True
        self.manifest['background'] = self.run_pack('background')
        (self.root/'background.npy').write_bytes(b'changed')
        self.run_pack(0, success=False)


if __name__ == '__main__':
    unittest.main()
