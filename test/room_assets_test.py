# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/guest'))
from room_assets import load_cohort, state_key
from room_state import source


class RoomAssetsTest(unittest.TestCase):
    now = 1796896800000

    def row(self, channel, value, **extra):
        return {'schema': 1, 'channel': channel, 'value': value, 'source': source(channel),
                'observed_at': datetime.datetime.fromtimestamp(self.now / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                'expires_at': self.now + 90000, **extra}

    def key(self, *rows, at=None, pose='closed'):
        return state_key({'schema': 1, 'records': list(rows)}, self.now if at is None else at, pose)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.background = np.ones((4, 8, 3), dtype='<f4')
        self.background_record = self.save('background.npy', self.background)
        self.background_record['context_sha256'] = hashlib.sha256(self.background.tobytes()).hexdigest()
        self.tile = {**self.save('tile.npy', np.full((2, 1, 2, 3), -.125, dtype='<f4')),
                     'x': 1, 'y': 2, 'width': 2, 'height': 1}
        self.manifest = {'schema': 2, 'kind': 'ambient-room-radiance-cohort', 'synthetic_fixture': True,
                         'state_sha256': self.key(), 'scene_sha256': 'c' * 64,
                         'width': 8, 'height': 4, 'exposure': 1.05, 'fps': 2, 'frames': 2,
                         'background': self.background_record, 'tiles': [self.tile]}

    def save(self, name, value):
        path = self.root / name
        np.save(path, value)
        return {'file': name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    def load(self, **overrides):
        path = self.root / 'cohort.json'
        path.write_text(json.dumps(self.manifest))
        arguments = {'expected_state': self.key(), 'expected_scene': 'c' * 64,
                     'max_asset_bytes': 1024 * 1024, 'expected_size': (8, 4), 'allow_fixture': True}
        arguments.update(overrides)
        return load_cohort(path, **arguments)

    def test_exact_context_loads_immutable_signed_frames_and_reconstructs(self):
        cohort = self.load()
        self.assertTrue(cohort.synthetic_fixture)
        for value in (cohort.background, cohort.patches[0].frames):
            with self.assertRaises(ValueError):
                value.setflags(write=True)
        compositor = cohort.compositor(backend='python')
        compositor.render(cohort.patches, 0)
        self.assertEqual(float(compositor.working[2, 1, 0]), .875)
        self.assertEqual(float(compositor.working[0, 0, 0]), 1)

    def test_default_refuses_fixture_and_wrong_context_scene_size_or_budget(self):
        for arguments in ({'allow_fixture': False}, {'expected_state': 'd' * 64},
                          {'expected_scene': 'e' * 64}, {'expected_size': (1920, 1080)},
                          {'max_asset_bytes': 100}, {'max_asset_bytes': True}):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                self.load(**arguments)

    def test_corruption_nonfinite_type_shape_and_trailing_data_fail(self):
        original = copy.deepcopy(self.manifest)
        for value in (np.ones((2, 1, 2, 3), dtype='<f8'), np.full((2, 1, 2, 3), np.nan, dtype='<f4'),
                      np.ones((1, 2, 2, 3), dtype='<f4'), np.array([{'pickle': 'refused'}], dtype=object)):
            self.manifest = copy.deepcopy(original)
            self.manifest['tiles'][0].update(self.save('tile.npy', value))
            with self.assertRaises(ValueError):
                self.load()
        self.manifest = copy.deepcopy(original)
        self.save('tile.npy', np.ones((2, 1, 2, 3), dtype='<f4'))
        with self.assertRaises(ValueError):
            self.load()
        path = self.root / 'tile.npy'
        path.write_bytes(path.read_bytes() + b'trailing')
        self.manifest['tiles'][0]['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):
            self.load()

    def test_paths_overlaps_duplicate_names_geometry_and_extra_fields_fail(self):
        original = copy.deepcopy(self.manifest)
        for change in ('traversal', 'absolute', 'symlink', 'overlap', 'duplicate', 'bounds', 'extra'):
            self.manifest = copy.deepcopy(original)
            tile = self.manifest['tiles'][0]
            if change == 'traversal': tile['file'] = '../tile.npy'
            elif change == 'absolute': tile['file'] = str(self.root / 'tile.npy')
            elif change == 'symlink':
                (self.root / 'link.npy').symlink_to(self.root / 'tile.npy')
                tile['file'] = 'link.npy'
            elif change == 'overlap':
                other = {**tile, **self.save('other.npy', np.zeros((2, 1, 2, 3), dtype='<f4'))}
                self.manifest['tiles'].append(other)
            elif change == 'duplicate':
                self.manifest['tiles'].append({**tile, 'x': 4})
            elif change == 'bounds': tile['x'] = 7
            elif change == 'extra': self.manifest['url'] = 'refused'
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load()

    def test_background_context_duplicate_json_and_manifest_symlink_fail(self):
        self.manifest['background']['context_sha256'] = '0' * 64
        with self.assertRaises(ValueError): self.load()
        path = self.root / 'bad.json'
        path.write_text('{"schema":2,"schema":2}')
        with self.assertRaises(ValueError):
            load_cohort(path, expected_state=self.key(), expected_scene='c' * 64, max_asset_bytes=100000)
        link = self.root / 'linked.json'
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            load_cohort(link, expected_state=self.key(), expected_scene='c' * 64, max_asset_bytes=100000)

    def test_key_ignores_record_order_but_tracks_each_channel_and_auxiliary_values(self):
        small, tall = self.row('lights.small', 'on'), self.row('lights.tall', 'off')
        self.assertEqual(self.key(small, tall), self.key(tall, small))
        self.assertNotEqual(self.key(small), self.key())
        self.assertNotEqual(self.key(self.row('outside.time', 'day')), self.key(self.row('outside.time', 'night')))
        self.assertNotEqual(self.key(self.row('printers.a1', 'printing', progress=10)),
                            self.key(self.row('printers.a1', 'printing', progress=20)))
        self.assertEqual(self.key(self.row('printers.a1', 'idle', progress=10)),
                         self.key(self.row('printers.a1', 'idle')))
        self.assertNotEqual(self.key(self.row('heating.temperature', 20, unit='C')),
                            self.key(self.row('heating.temperature', 20, unit='F')))
        self.assertEqual(self.key(self.row('heating.temperature', 20, unit='C')),
                         self.key(self.row('heating.temperature', 20.0, unit='C')))
        self.assertEqual(self.key(self.row('cheerlights.color', '#aabbcc')),
                         self.key(self.row('cheerlights.color', '#AABBCC')))

    def test_stale_auxiliary_fields_are_removed_and_wardrobe_pose_is_explicit(self):
        record = self.row('printers.a1', 'printing', progress=90)
        self.assertEqual(self.key(record, at=self.now + 90001), self.key(at=self.now + 90001))
        self.assertNotEqual(self.key(self.row('lights.tall', 'unknown')),
                            self.key(self.row('lights.tall', 'unavailable')))
        self.assertNotEqual(self.key(pose='open'), self.key(pose='closed'))
        with self.assertRaises(ValueError): self.key(pose=None)
        with self.assertRaises(ValueError): self.key(self.row('wardrobe.door', 'open'), pose='closed')
