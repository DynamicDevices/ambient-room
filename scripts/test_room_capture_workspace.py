# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import unittest
from unittest.mock import patch
import test_retire_room_light_capture as fixtures

workspace = fixtures.archive.module('capture_workspace_tests', 'room-capture-workspace.py')


class WorkspaceTests(fixtures.RetirementTests):
    def setUp(self):
        super().setUp()
        patch.object(workspace, 'retirement', fixtures.retirement).start()
        patch.object(workspace, 'archive', fixtures.archive).start()

    def test_existing_raw_capture_uses_original_without_cleanup(self):
        with workspace.capture_workspace(self.target, scene_bundle=None) as path:
            self.assertEqual(path, self.target)
        self.assertEqual(len(list(self.target.glob('*.rgba16'))), 3)

    def test_retired_capture_restores_and_cleans_only_temporary_copy(self):
        self.retire()
        with workspace.capture_workspace(self.target, scene_bundle=None) as path:
            self.assertNotEqual(path, self.target)
            self.assertEqual(len(list(path.glob('*.rgba16'))), 3)
            restored = path
        self.assertFalse(restored.exists())
        self.assertTrue((self.target/'capture.json').exists())
        self.assertTrue((self.bundle/'archive.json').exists())

    def test_partial_original_is_not_silently_repaired(self):
        (self.target/'raw-retirement.json').write_text('{}')
        (self.target/'frame-0.rgba16').unlink()
        with self.assertRaisesRegex(ValueError, 'partially retired'):
            with workspace.capture_workspace(self.target, scene_bundle=None):
                self.fail('unexpected workspace')

    def test_changed_validation_copy_is_preserved_and_refused(self):
        self.retire()
        with self.assertRaisesRegex(ValueError, 'raw frame changed'):
            with workspace.capture_workspace(self.target, scene_bundle=None) as path:
                (path/'frame-0.rgba16').write_bytes(b'z'*256)
                restored = path
        self.assertTrue(restored.exists())
        self.assertEqual(len(list(restored.glob('*.rgba16'))), 3)

    def test_exception_still_cleans_unchanged_validation_copy(self):
        self.retire()
        with self.assertRaisesRegex(RuntimeError, 'numerical check failed'):
            with workspace.capture_workspace(self.target, scene_bundle=None) as path:
                restored = path
                raise RuntimeError('numerical check failed')
        self.assertFalse(restored.exists())


if __name__ == '__main__':
    unittest.main()
