# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Boundary unit tests with stubbed screen/artwork; real pixels checked offline."""
import copy
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_compositor import display_rgb
from room_monitor_screen import MonitorScreenRenderer
from room_player_artwork import PreparedPlayerArtwork
from room_player_renderer import PlayerRoomRenderer, monitor_context_digest
from room_state import VALUES, source


class PlayerRoomTests(unittest.TestCase):
    def setUp(self):
        self.now = 1796958000000
        self.values = [dict(schema=1, channel=channel, source=source(channel), value='music' if channel == 'monitors.soldering'
            else '#abcdef' if channel == 'cheerlights.color' else 'unknown') for channel in VALUES]
        self.snapshot = {'schema': 1, 'records': [{**row, 'observed_at': '2026-12-11T03:00:00.000Z',
            'expires_at': self.now + 90000} for row in self.values]}
        self.context = monitor_context_digest(self.values, 0)
        self.screen = object.__new__(MonitorScreenRenderer)
        self.screen._binding = ('a' * 64, 'b' * 64, self.context)
        self.radiance = np.full((48, 74, 3), .25, np.float32)
        self.screen.render = lambda texture, **bindings: self.radiance
        self.artwork = object.__new__(PreparedPlayerArtwork)
        self.colours = []
        def texture(playback, *, cheerlights_color=None):
            self.colours.append(cheerlights_color)
            return np.zeros((360, 640, 3), np.uint8)
        self.artwork.texture = texture
        self.base = np.full((1080, 1920, 3), 7, np.uint8)
        self.renderer = PlayerRoomRenderer(lambda *args: self.base, self.screen, self.artwork,
            scene_sha256='a' * 64, backend_sha256='b' * 64, allow_fixture=True, backend='python')

    def test_only_screen_changes_and_output_does_not_mutate_or_retain_base(self):
        output = self.renderer(self.snapshot, self.now, 0, {})
        np.testing.assert_array_equal(output[530:578, 468:542], display_rgb(self.radiance))
        restored = output.copy();restored[530:578, 468:542] = 7
        np.testing.assert_array_equal(restored, self.base)
        self.assertTrue(np.all(self.base == 7))
        self.assertEqual(self.colours, ['#abcdef'])
        self.base[:] = 0
        self.assertEqual(output[0, 0, 0], 7)
        with self.assertRaises(ValueError):
            output.setflags(write=True)

    def test_context_is_order_and_freshness_independent_but_not_state_or_phase_independent(self):
        self.assertEqual(monitor_context_digest(list(reversed(self.snapshot['records'])), 0), self.context)
        changed = copy.deepcopy(self.snapshot)
        next(row for row in changed['records'] if row['channel'] == 'lights.tall')['value'] = 'on'
        with self.assertRaises(ValueError):
            self.renderer(changed, self.now, 0, {})
        with self.assertRaises(ValueError):
            self.renderer(self.snapshot, self.now, .05, {})
        with self.assertRaises(ValueError):
            monitor_context_digest(self.values[:-1], 0)

    def test_other_presets_do_not_request_player_art_and_missing_image_fails(self):
        snapshot = copy.deepcopy(self.snapshot)
        next(row for row in snapshot['records'] if row['channel'] == 'monitors.soldering')['value'] = 'printing'
        self.assertIs(self.renderer(snapshot, self.now, 0, {}), self.base)
        self.assertEqual(self.colours, [])
        self.artwork.texture = lambda *args, **kwargs: None
        with self.assertRaises(ValueError):
            self.renderer(self.snapshot, self.now, 0, {})
