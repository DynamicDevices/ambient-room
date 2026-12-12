# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import os
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts/guest'))
from room_compositor import display_rgb
from room_native_compositor import DisplayTransform
from room_player_renderer import PlayerRoomRenderer
import test_room_player_renderer as player_fixtures
import test_room_status_motion_renderer as status_fixtures

BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


class DisplaySelectionTests(unittest.TestCase):
    def test_explicit_native_path_or_python_reference(self):
        for kwargs in ({},dict(native_executable='relative'),dict(backend='other'),
                       dict(backend='python',native_executable='/unused')):
            with self.assertRaises(ValueError):DisplayTransform(**kwargs)
        with self.assertRaises(OSError):DisplayTransform(native_executable='/nonexistent/ambient-room')
        with DisplayTransform(backend='python') as reference:
            np.testing.assert_array_equal(reference.display(np.ones((1,1,3),np.float32)),
                                          display_rgb(np.ones((1,1,3),np.float32)))


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeDisplayTests(unittest.TestCase):
    def test_banded_display_matches_reference_and_retains_immutable_output(self):
        for dtype in (np.float16,np.float32):
            for exposure in (.25,1.05,3.0):
                linear=np.random.default_rng(42).uniform(0,20,(80,129,3)).astype(dtype)
                linear[::3,::5]=0;linear[::7,::11]=65504
                if dtype==np.float32:linear[0,0]=65505
                with DisplayTransform(exposure,native_executable=BINARY) as native:
                    result=native.display(linear)
                    self.assertEqual(result.tobytes(),display_rgb(linear,exposure).tobytes())
                    before=result.tobytes()
                    native.display(np.zeros_like(linear))
                    self.assertEqual(result.tobytes(),before)
                    with self.assertRaises(ValueError):result.setflags(write=True)
                self.assertEqual(native._native.process.returncode,0)

    def test_invalid_regions_do_not_change_native_protocol_state(self):
        with DisplayTransform(native_executable=BINARY) as native:
            valid=np.ones((40,9,3),np.float32)
            expected=native.display(valid).tobytes()
            for invalid in (valid[:0],valid.astype(np.float64),valid[:,:,:2],
                            np.full_like(valid,np.inf),np.full_like(valid,-1),
                            np.full_like(valid,np.nan)):
                with self.assertRaises(ValueError):native.display(invalid)
            self.assertEqual(native.display(valid).tobytes(),expected)


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativePlayerDisplayTests(player_fixtures.PlayerRoomTests):
    def setUp(self):
        super().setUp()
        previous=self.renderer
        self.renderer=PlayerRoomRenderer(previous._full,previous._screen,previous._artwork,
            scene_sha256=previous._scene,backend_sha256=previous._backend,
            allow_fixture=True,native_executable=BINARY)
        self.addCleanup(self.renderer.close)


@unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeStatusDisplayTests(status_fixtures.StatusMotionRendererTests):
    def renderer(self,**kwargs):
        kwargs.update(backend='rust',native_executable=BINARY)
        renderer=super().renderer(**kwargs)
        self.addCleanup(renderer.close)
        return renderer


if __name__=='__main__':unittest.main()
