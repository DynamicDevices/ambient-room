# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import os
import unittest

import test_room_region_motion as fixtures

BINARY = os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


@unittest.skipUnless(BINARY, 'set AMBIENT_NATIVE_COMPOSITOR to compiled diagnostic')
class NativeRegionMotionTests(fixtures.LinearRegionMotionTests):
    """Existing independent linear/freshness/refusal checks, using real Rust."""
    def load(self, **changes):
        changes.update(backend='rust', native_executable=BINARY)
        response = super().load(**changes)
        self.addCleanup(response.close)
        return response

    def test_preparer_and_writer_do_not_share_a_native_pipe(self):
        selection = self.selection()
        self.response.render_selection(selection, 26, clock=lambda: 1)
        self.assertNotEqual(self.response._native.process.pid,
                            self.reference._native.process.pid)


if __name__ == '__main__':
    unittest.main()
