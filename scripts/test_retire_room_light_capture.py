# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from test_room_light_capture_archive import ArchiveTests, archive

retirement = archive.module('test_retirement', 'retire-room-light-capture.py')


class RetirementTests(ArchiveTests):
    def setUp(self):
        super().setUp()
        self.base = self.base.rename(self.parent/'joint-light-base')
        self.target = self.target.rename(self.parent/'joint-light-target')
        patch.object(retirement, 'archive', archive).start()
        patch.object(retirement, 'ROOT', self.parent).start()
        self.gate = patch.object(retirement, 'compiled', return_value=1).start()
        self.packing = self.base/'motion-light-response-test'
        self.packing.mkdir()
        self.pack()

    def retire(self):
        return retirement.retire(self.target, self.base, self.bundle, self.packing, scene_bundle=None)

    def test_retirement_keeps_anchor_metadata_and_recovery(self):
        result = self.retire()
        self.assertTrue(result['complete'])
        self.assertEqual(len(list(self.target.glob('*.rgba16'))), 0)
        self.assertEqual(len(list(self.base.glob('*.rgba16'))), 3)
        self.assertTrue((self.target/'capture.json').is_file())
        self.assertTrue((self.bundle/'archive.json').is_file())
        self.assertEqual(list(self.parent.glob('full-room-restored-*')), [])
        self.assertTrue(json.loads((self.target/'raw-retirement.json').read_bytes())['complete'])

    def test_anchor_and_outside_directory_refused(self):
        with self.assertRaisesRegex(ValueError, 'never retire'):
            retirement.retire(self.base, self.base, self.bundle, self.packing, scene_bundle=None)
        with self.assertRaisesRegex(ValueError, 'exact owned'):
            retirement.retire(self.parent, self.base, self.bundle, self.packing, scene_bundle=None)

    def test_uncompiled_capture_keeps_every_raw_frame(self):
        self.gate.side_effect = ValueError('not compiled')
        with self.assertRaisesRegex(ValueError, 'not compiled'):
            self.retire()
        self.assertEqual(len(list(self.target.glob('*.rgba16'))), 3)

    def test_source_change_stops_before_any_unlink(self):
        (self.target/'frame-1.rgba16').write_bytes(b'z'*256)
        with self.assertRaisesRegex(ValueError, 'raw frame changed'):
            self.retire()
        self.assertEqual(len(list(self.target.glob('*.rgba16'))), 3)

    def test_existing_receipt_prevents_blind_retry(self):
        (self.target/'raw-retirement.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'existing retirement'):
            self.retire()


if __name__ == '__main__':
    unittest.main()
