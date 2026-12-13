# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Actual source-bound monitor/artwork file loading; no full-room acceptance."""
import copy
import json
import os
import unittest
from unittest.mock import patch

import test_room_monitor_light as fixtures
import test_room_player_artwork as artwork_fixtures
from room_animation_assets import _sha
from room_native_lighting_player_config import load_lighting_player_parts

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


@unittest.skipUnless(BINARY, 'native binary required')
class LightingPlayerConfigTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MonitorLightAdmissionTests()
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.art = artwork_fixtures.PreparedArtworkTests()
        self.art.setUp();self.addCleanup(self.art.doCleanups)
        self.root = self.fixture.root
        art_path = self.art.root/'artwork.json'
        art_raw = json.dumps(self.art.manifest).encode();art_path.write_bytes(art_raw)
        self.manifest = dict(schema=1, kind='ambient-room-native-lighting-player-assets',
            synthetic_fixture=True, scene_sha256=self.fixture.scene, geometry_sha256=self.fixture.geometry,
            backend_sha256=self.fixture.backend, player_source_sha256=self.art.sha,
            monitor=dict(file=str(self.fixture.path), sha256=self.fixture.digest),
            artwork=dict(file=str(art_path), sha256=_sha(art_raw)))
        self.write()

    def write(self):
        raw = json.dumps(self.manifest).encode()
        self.path = self.root/'lighting-player.json';self.path.write_bytes(raw)
        self.row = dict(file=self.path.name, sha256=_sha(raw))

    def load(self, **changes):
        options = dict(expected_scene=self.fixture.scene, expected_geometry=self.fixture.geometry,
            native_executable=BINARY, max_asset_bytes=256*1024*1024)
        return load_lighting_player_parts(self.row, self.root, **{**options, **changes})

    def test_explicit_complete_cycle_is_bound_into_the_same_region(self):
        path,digest=self.fixture.make_cycle()
        self.manifest['cycle']=dict(file=str(path),sha256=digest);self.write()
        parts=self.load()
        try:
            self.assertEqual(parts.region._cycle_evidence.manifest_sha256,digest)
            parts.region.prepare(self.fixture.snapshot,fixtures.NOW,4.)
        finally:
            parts.region.close();parts.artwork.close()

    def test_changed_cycle_refuses_instead_of_falling_back_to_phase_zero(self):
        path,digest=self.fixture.make_cycle()
        self.manifest['cycle']=dict(file=str(path),sha256=digest);self.write()
        path.write_bytes(b'changed cycle')
        with patch('room_monitor_light.NativeReferenceBands') as native:
            with self.assertRaises(ValueError):self.load()
            native.assert_not_called()

    def test_real_assets_load_without_starting_workers_and_close_normally(self):
        parts = self.load()
        try:
            texture = parts.artwork.texture(self.art.snapshot)
            self.assertEqual(texture.shape, (360, 640, 3))
            self.assertFalse(texture.flags.writeable)
            self.assertIsNone(parts.region._cached)
        finally:
            parts.region.close();parts.artwork.close()
        self.assertIsNone(parts.artwork._fd)
        self.assertEqual(parts.region._native.process.returncode, 0)

    def test_descriptor_source_context_backend_and_asset_hashes_are_exact(self):
        original = copy.deepcopy(self.manifest)
        for field in ('scene_sha256', 'geometry_sha256', 'backend_sha256', 'player_source_sha256'):
            self.manifest = copy.deepcopy(original);self.manifest[field] = 'a'*64;self.write()
            with self.subTest(field=field), self.assertRaises(ValueError): self.load()
        for field in ('monitor', 'artwork'):
            self.manifest = copy.deepcopy(original);self.manifest[field]['sha256'] = 'a'*64;self.write()
            with self.subTest(field=field), self.assertRaises(ValueError): self.load()
        self.manifest = copy.deepcopy(original);self.manifest['synthetic_fixture'] = False;self.write()
        with self.assertRaises(ValueError): self.load()

    def test_artwork_is_closed_if_native_monitor_load_fails(self):
        from room_player_artwork import PreparedPlayerArtwork
        captured = []
        def create(*args, **kwargs):
            result = PreparedPlayerArtwork(*args, **kwargs);captured.append(result);return result
        with patch('room_native_lighting_player_config.PreparedPlayerArtwork', side_effect=create), \
             patch('room_native_lighting_player_config.load_monitor_light', side_effect=ValueError('monitor')):
            # Retain the actual instance to prove failure closes its FD.
            with self.assertRaisesRegex(ValueError, 'monitor'): self.load()
            self.assertIsNone(captured[0]._fd)


if __name__ == '__main__': unittest.main()
