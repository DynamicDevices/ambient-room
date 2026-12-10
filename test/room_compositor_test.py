# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import datetime
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/guest'))
from room_compositor import Sprite, SparseCompositor, render_plan, LinearSprite, LinearSparseCompositor, RadiancePatch, display_rgb
from room_state import source


class RoomCompositorTest(unittest.TestCase):
    now = 1796896800000

    def row(self, channel, value, **extra):
        return {'schema': 1, 'channel': channel, 'value': value, 'source': source(channel),
                'observed_at': datetime.datetime.fromtimestamp(self.now/1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                'expires_at': self.now + 90000, **extra}

    def plan(self, *rows, at=None):
        return render_plan({'schema': 1, 'records': list(rows)}, self.now if at is None else at)

    def test_missing_and_expired_channels_never_inherit_preview_or_auxiliary_values(self):
        plan = self.plan()
        self.assertEqual(len(plan['observations']), 18)
        self.assertTrue(all(row['value'] == 'unknown' for row in plan['observations'].values()))
        rows = [self.row('printers.a1', 'printing', progress=55), self.row('heating.temperature', 20.5, unit='C'), self.row('cheerlights.color', '#ff0000')]
        plan = self.plan(*rows, at=self.now+90000)
        self.assertEqual(plan['printers']['a1']['state'], 'unknown')
        self.assertIsNone(plan['printers']['a1']['progress'])
        self.assertIsNone(plan['heating']['temperature'])
        self.assertIsNone(plan['cheerlights']['shelf'])
        with self.assertRaises(ValueError):
            self.plan(rows[0], rows[0])

    def test_full_room_selection_preserves_independence_and_illuminates_only_requested_targets(self):
        rows = [self.row('lights.small', 'on'), self.row('lights.tall', 'off'),
                self.row('printers.a1', 'paused', progress=43), self.row('printers.h2c', 'printing', progress=20),
                self.row('panda.presence', 'present'), self.row('riley.presence', 'present'),
                self.row('christmas.mode', 'on'), self.row('cheerlights.color', '#00ff80'),
                self.row('heating.demand', 'off'), self.row('heating.temperature', 22, unit='C')]
        plan = self.plan(*rows)
        self.assertEqual(plan['lights']['small'], 'on')
        self.assertEqual(plan['lights']['tall'], 'off')
        self.assertFalse(plan['printers']['a1']['moving'])
        self.assertTrue(plan['printers']['h2c']['moving'])
        self.assertEqual(plan['heating']['demand'], 'off')
        self.assertEqual(set(plan['cheerlights'].values()), {'#00ff80'})
        plan = self.plan(*rows, self.row('scalextric.mode', 'on'))
        self.assertEqual(plan['pets'], {'panda': False, 'riley': False})
        self.assertFalse(plan['rug'])
        self.assertIsNone(plan['cheerlights']['collar'])

    def test_unavailable_printer_never_has_progress_or_motion(self):
        plan = self.plan(self.row('printers.a1', 'unavailable', progress=90))
        self.assertEqual(plan['printers']['a1'], {'state': 'unavailable', 'progress': None, 'moving': False})

    def test_alpha_order_and_source_images_remain_unchanged(self):
        compositor = SparseCompositor(8, 4)
        background = np.full((4, 8, 3), 100, dtype=np.uint8)
        pixels = np.zeros((1, 2, 2, 4), dtype=np.uint8)
        pixels[0] = [200, 0, 0, 128]
        sprite = Sprite(pixels, 2, 1)
        result = compositor.render(background, [sprite], 0).copy()
        np.testing.assert_array_equal(result[1, 2], [150, 50, 50])
        np.testing.assert_array_equal(result[0, 0], [100, 100, 100])
        self.assertTrue(np.all(background == 100))
        cover = np.full((1, 1, 1, 4), [0, 0, 255, 255], dtype=np.uint8)
        result = compositor.render(background, [sprite, Sprite(cover, 2, 1)], 0)
        np.testing.assert_array_equal(result[1, 2], [0, 0, 255])
        np.testing.assert_array_equal(pixels[0, 0, 0], [200, 0, 0, 128])

    def test_animation_colour_and_longitude_seam(self):
        compositor = SparseCompositor(8, 4)
        background = np.zeros((4, 8, 3), dtype=np.uint8)
        pixels = np.full((2, 1, 3, 4), 255, dtype=np.uint8)
        pixels[1, :, :, :3] = 100
        sprite = Sprite(pixels, 7, 1, fps=2, tint='#00ff80')
        result = compositor.render(background, [sprite], 0)
        for x in (7, 0, 1):
            np.testing.assert_array_equal(result[1, x], [0, 255, 128])
        result = compositor.render(background, [sprite], .5)
        np.testing.assert_array_equal(result[1, 0], [0, 100, 50])
        np.testing.assert_array_equal(result[1, 2], [0, 0, 0])

    def test_invalid_dimensions_times_alpha_and_tint_fail_closed(self):
        for now in (float('nan'), float('inf'), None, True):
            with self.assertRaises(ValueError):
                render_plan({'schema': 1, 'records': []}, now)
        with self.assertRaises(ValueError):
            render_plan({'schema': True, 'records': []}, self.now)
        with self.assertRaises(ValueError):
            SparseCompositor(3840, 2160)
        with self.assertRaises(ValueError):
            Sprite(np.zeros((1, 2, 2, 3), dtype=np.uint8), 0, 0)
        with self.assertRaises(ValueError):
            Sprite(np.zeros((1, 2, 2, 4), dtype=np.uint8), 0, 0, tint='url()')
        compositor = SparseCompositor(8, 4)
        background = np.zeros((4, 8, 3), dtype=np.uint8)
        for time in (-1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                compositor.render(background, [], time)
        with self.assertRaises(ValueError):
            compositor.render(background, [Sprite(np.zeros((1, 2, 2, 4), dtype=np.uint8), 0, 3)], 0)


class LinearCompositorTest(unittest.TestCase):
    def test_signed_radiance_includes_shadow_and_preserves_exact_background_binding(self):
        background=np.ones((4,8,3),dtype=np.float32)
        renderer=LinearSparseCompositor(background)
        delta=np.full((1,2,2,3),-.5,dtype=np.float32)
        patch=RadiancePatch(delta,2,1,renderer.background_sha256)
        result=renderer.render([patch],0).copy()
        np.testing.assert_array_equal(renderer.working[1:3,2:4],np.full((2,2,3),.5,dtype=np.float32))
        np.testing.assert_array_equal(result[1,2],display_rgb(np.full(3,.5,dtype=np.float32)))
        before=renderer.output.copy()
        with self.assertRaises(ValueError):
            renderer.render([RadiancePatch(delta,2,1,'0'*64)],0)
        np.testing.assert_array_equal(renderer.output,before)
        np.testing.assert_array_equal(renderer.render([],1),display_rgb(background))

    def test_interacting_changes_require_joint_cohort_including_longitude_seam(self):
        renderer=LinearSparseCompositor(np.ones((4,8,3),dtype=np.float32))
        delta=np.full((1,1,2,3),-.2,dtype=np.float32)
        first=RadiancePatch(delta,7,1,renderer.background_sha256)
        second=RadiancePatch(delta,0,1,renderer.background_sha256)
        with self.assertRaises(ValueError):renderer.render([first,second],0)
        alpha=LinearSprite(np.ones((1,1,1,4),dtype=np.float32),0,1)
        with self.assertRaises(ValueError):renderer.render([first,alpha],0)
        disjoint=RadiancePatch(delta,2,1,renderer.background_sha256)
        renderer.render([first,disjoint],0)
        for x in (7,0,2,3):np.testing.assert_allclose(renderer.working[1,x],[.8]*3)

    def test_radiance_patch_rejects_nonfinite_wrong_shape_and_invalid_context_digest(self):
        for pixels in (np.zeros((1,1,1,4),dtype=np.float32),np.full((1,1,1,3),np.nan,dtype=np.float32),np.zeros((1,1,1,3),dtype=np.float16)):
            with self.assertRaises(ValueError):RadiancePatch(pixels,0,0,'0'*64)
        with self.assertRaises(ValueError):RadiancePatch(np.zeros((1,1,1,3),dtype=np.float32),0,0,'unbound')

    def test_blend_precedes_display_mapping_and_dropped_sprites_leave_no_ghost(self):
        background = np.ones((4, 8, 3), dtype=np.float32)
        renderer = LinearSparseCompositor(background)
        frame = np.array([[[[.5, 0, 0, .5]]]], dtype=np.float32)
        actual = renderer.render([LinearSprite(frame, 2, 1)], 0).copy()
        np.testing.assert_array_equal(actual[1, 2], display_rgb(np.array([1, .5, .5], dtype=np.float32)))
        np.testing.assert_allclose(renderer.working[1, 2], [1, .5, .5])
        np.testing.assert_array_equal(renderer.render([], .05), display_rgb(background))
        np.testing.assert_array_equal(background, np.ones_like(background))
        np.testing.assert_array_equal(frame, [[[[.5, 0, 0, .5]]]])

    def test_back_to_front_order_and_seam_are_applied_in_linear_space(self):
        background = np.zeros((4, 8, 3), dtype=np.float32)
        renderer = LinearSparseCompositor(background)
        red = np.full((1, 1, 3, 4), [1, 0, 0, 1], dtype=np.float32)
        blue = np.full((1, 1, 1, 4), [0, 0, 1, 1], dtype=np.float32)
        output = renderer.render([LinearSprite(red, 7, 1), LinearSprite(blue, 0, 1)], 0)
        np.testing.assert_array_equal(output[1, 0], display_rgb(np.array([0, 0, 1], dtype=np.float32)))
        for x in (7, 1):
            np.testing.assert_array_equal(output[1, x], display_rgb(np.array([1, 0, 0], dtype=np.float32)))
        np.testing.assert_array_equal(output[1, 2], [0, 0, 0])

    def test_animation_and_tint_use_srgb_to_linear_not_display_byte_multiplication(self):
        renderer = LinearSparseCompositor(np.zeros((2, 4, 3), dtype=np.float32))
        frames = np.ones((2, 1, 1, 4), dtype=np.float16)
        frames[1, :, :, :3] = .5
        sprite = LinearSprite(frames, 1, 0, fps=2, tint='#808080')
        renderer.render([sprite], 0)
        expected = ((128/255+.055)/1.055)**2.4
        np.testing.assert_allclose(renderer.working[0, 1], [expected]*3, rtol=1e-6)
        renderer.render([sprite], .5)
        np.testing.assert_allclose(renderer.working[0, 1], [expected*.5]*3, rtol=1e-6)

    def test_hdr_radiance_is_not_clipped_before_tone_mapping(self):
        values = np.array([[0, 0, 0], [.05, .05, .05], [1, 1, 1], [10, 10, 10]], dtype=np.float32)
        display = display_rgb(values)
        np.testing.assert_array_equal(display[0], [0, 0, 0])
        self.assertTrue(np.all(display[1] < display[2]))
        self.assertTrue(np.all(display[2] < display[3]))
        self.assertTrue(np.all(display >= 0))
        self.assertTrue(np.all(display <= 255))

    def test_invalid_hdr_alpha_dimensions_and_time_fail_closed(self):
        for bad in (float('nan'), float('inf'), -1):
            with self.assertRaises(ValueError):
                display_rgb(np.full((1, 1, 3), bad, dtype=np.float32))
        for bad in (np.zeros((1, 1, 3), dtype=np.uint8), np.zeros((1, 1, 3), dtype=np.float64)):
            with self.assertRaises(ValueError):
                display_rgb(bad)
        with self.assertRaises(ValueError):
            display_rgb(np.full((1, 1, 3), 1e38, dtype=np.float32))
        for rgba in ([0, 0, 0, 2], [0, 0, 0, -1], [1, 0, 0, 0]):
            with self.assertRaises(ValueError):
                LinearSprite(np.array([[[rgba]]], dtype=np.float32), 0, 0)
        renderer = LinearSparseCompositor(np.zeros((2, 4, 3), dtype=np.float32))
        for bad in (-1, float('nan'), True):
            with self.assertRaises(ValueError):
                renderer.render([], bad)
        with self.assertRaises(ValueError):
            renderer.render([LinearSprite(np.ones((1, 2, 2, 4), dtype=np.float32), 0, 1)], 0)


if __name__ == '__main__':
    unittest.main()
