# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

spec = importlib.util.spec_from_file_location('pack_native_player', Path(__file__).with_name('pack-room-native-player.py'))
packer = importlib.util.module_from_spec(spec); spec.loader.exec_module(packer)


def png(pixels):
    output = io.BytesIO(); Image.fromarray(pixels).save(output, format='PNG')
    return output.getvalue()


class NativePlayerPackTests(unittest.TestCase):
    def test_neutral_preparation_changes_only_the_declared_indicator(self):
        rng = np.random.default_rng(42)
        original = np.full((360, 640, 4), 255, np.uint8)
        original[:, :, :3] = rng.integers(0, 256, (360, 640, 3), dtype=np.uint8)
        expected = original.copy(); expected[22:28, 600:610, :3] = [90, 98, 107]
        output = packer.neutral_artwork(png(original))
        with Image.open(io.BytesIO(output)) as image:
            np.testing.assert_array_equal(np.array(image), expected)

    def test_bad_image_extent_and_transparency_refused(self):
        for pixels in (np.full((2, 2, 4), 255, np.uint8), np.zeros((360, 640, 4), np.uint8)):
            with self.assertRaises(ValueError):
                packer.neutral_artwork(png(pixels))

    def test_invalid_operation_inputs_refused_before_any_native_execution(self):
        for kwargs in ({'wardrobe_pose':'half-open','max_asset_bytes':1024},
                       {'wardrobe_pose':'open','max_asset_bytes':True}):
            with self.assertRaises(ValueError):
                packer.pack(Path('/unused'),Path('/unused'),Path('/unused'),**kwargs)
        with self.assertRaises(ValueError):
            packer.pack(Path('/unused'),Path('/unused'),Path('relative'),wardrobe_pose='open',max_asset_bytes=1024)

    def test_unqualified_origin_or_changed_source_rejected_without_creating_pack(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            native = root / 'not-executed'; native.write_bytes(b'placeholder')
            capture = root / 'capture'; capture.mkdir()
            manifest = {'complete': True, 'artwork_origin':'browser-canvas-export','mip_mode':'canonical'}
            (capture / 'sampling.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'original-byte canonical'):
                packer.pack(capture, root, native, wardrobe_pose='open', max_asset_bytes=1024)
            manifest['artwork_origin'] = 'original-source-prepared-bytes'
            manifest['player_source_sha256'] = '0'*64
            (capture / 'sampling.json').write_text(json.dumps(manifest))
            (capture / 'room-player-display.js').write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError,'source identity mismatch'):
                packer.pack(capture, root, native, wardrobe_pose='open', max_asset_bytes=1024)
            self.assertFalse(list(root.glob('native-player-*')))


if __name__ == '__main__':
    unittest.main()
