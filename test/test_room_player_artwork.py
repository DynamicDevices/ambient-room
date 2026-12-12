# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import copy
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_player_artwork import PreparedPlayerArtwork, player_artwork_key


class PreparedArtworkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.snapshot = dict(tracks=[dict(id='one', title='Quiet', durationSeconds=1.5)], index=0,
            elapsedSeconds=.75, status='playing', playing=True, levels=None, transitionTitle=None)
        self.key = player_artwork_key(self.snapshot)
        self.source = b'original artwork fixture'
        self.sha = hashlib.sha256(self.source).hexdigest()
        (self.root / 'room-player-display.js').write_bytes(self.source)
        self.file = hashlib.sha256(self.key.encode()).hexdigest() + '.png'
        Image.new('RGB', (640, 360), '#5a626b').save(self.root / self.file)
        raw = (self.root / self.file).read_bytes()
        self.manifest = dict(schema=1, kind='ambient-room-prepared-player-artwork', prepared_only=True,
            colour_policy='neutral-only', width=640, height=360, player_source_sha256=self.sha,
            records=[dict(key=self.key, file=self.file, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))])

    def loader(self):
        result = PreparedPlayerArtwork(self.root, self.manifest, player_source_sha256=self.sha, allow_fixture=True)
        self.addCleanup(result.close)
        return result

    def test_key_matches_javascript_and_refuses_unmeasured_or_invalid_metadata(self):
        self.assertEqual(self.key, '[1,[["one","Quiet",72000]],0,0,"playing",null,null]')
        self.assertEqual(player_artwork_key({**self.snapshot, 'elapsedSeconds': .99}), self.key)
        for field, value in (('elapsedSeconds', float('nan')), ('levels', [.2]), ('index', True),
                             ('transitionTitle', '\n'), ('playing', False)):
            with self.assertRaises(ValueError):
                player_artwork_key({**self.snapshot, field: value})

    def test_owned_cache_dynamic_indicator_and_missing_key_never_reuses_old_title(self):
        loader = self.loader()
        self.manifest['records'][0]['file'] = 'untrusted.png'
        coloured = loader.texture(self.snapshot, cheerlights_color='#Ab12Cd')
        neutral = loader.texture(self.snapshot)
        np.testing.assert_array_equal(coloured[22, 600], [171, 18, 205])
        np.testing.assert_array_equal(neutral[22, 600], [90, 98, 107])
        self.assertEqual(np.count_nonzero(np.any(coloured != neutral, axis=2)), 60)
        with self.assertRaises(ValueError):
            coloured.setflags(write=True)
        self.assertIsNone(loader.texture({**self.snapshot, 'elapsedSeconds': 1}))
        np.testing.assert_array_equal(coloured[22, 600], [171, 18, 205])
        loader.close()
        with self.assertRaises(ValueError):
            loader.texture(self.snapshot)

    def test_requires_fixture_source_hash_and_safe_regular_asset(self):
        with self.assertRaises(ValueError):
            PreparedPlayerArtwork(self.root, self.manifest, player_source_sha256=self.sha)
        (self.root / 'room-player-display.js').write_bytes(b'changed source')
        with self.assertRaises(ValueError):
            self.loader()
        (self.root / 'room-player-display.js').write_bytes(self.source)
        (self.root / self.file).unlink()
        (self.root / self.file).symlink_to(self.root / 'room-player-display.js')
        loader = self.loader()
        with self.assertRaises(OSError):
            loader.texture(self.snapshot)

    def test_rejects_changed_png_and_path_traversal(self):
        loader = self.loader()
        (self.root / self.file).write_bytes(b'changed PNG')
        with self.assertRaises(ValueError):
            loader.texture(self.snapshot)
        manifest = copy.deepcopy(self.manifest)
        manifest['records'][0]['file'] = '../other.png'
        with self.assertRaises(ValueError):
            PreparedPlayerArtwork(self.root, manifest, player_source_sha256=self.sha, allow_fixture=True)
