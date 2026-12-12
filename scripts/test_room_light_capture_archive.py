# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Small codec/container integrity tests, separate from full capture admission."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('full_archive', Path(__file__).with_name('room-light-capture-archive.py'))
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


@unittest.skipUnless(Path('/usr/bin/zstd').is_file(), 'installed zstd required')
class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.base, self.target = self.parent/'base', self.parent/'target'
        for root, offset in ((self.base, 0), (self.target, 1)):
            root.mkdir()
            rows = []
            for index in range(3):
                raw = bytes([index+offset])*256
                name = f'frame-{index}.rgba16'
                (root/name).write_bytes(raw)
                rows.append(dict(file=name, sha256=archive.shared._sha(raw)))
            header = dict(case='pets', scene_sha256='1'*64, graphics={'renderer': 'unit'},
                          width=1920, height=1080, exposure=1.05, strip_rows=32,
                          active=[], rows=[], seconds=offset/20, completed=rows)
            (root/'capture.json').write_text(json.dumps(header))
        # Isolate archive integrity with small byte buffers. Real full-resolution
        # validation is exercised by the unmocked integration run, not here.
        self.addCleanup(patch.stopall)
        patch.object(archive, 'FRAME_BYTES', 256).start()
        patch.object(archive, 'header', side_effect=lambda root, bundle:
                     ((Path(root)/'capture.json').read_bytes(), json.loads((Path(root)/'capture.json').read_bytes()))).start()
        self.reader = patch.object(archive.diagnostic, 'read_capture').start()

    def pack(self):
        self.bundle = Path(archive.archive(self.target, self.base, self.parent, scene_bundle=None)['directory'])

    def restore(self):
        return archive.restore(self.bundle, self.base, self.parent, scene_bundle=None)

    def test_roundtrip_preserves_every_original_byte(self):
        original = {p.name: p.read_bytes() for p in self.target.iterdir()}
        self.pack()
        restored = Path(self.restore()['directory'])
        self.assertEqual(original, {p.name: p.read_bytes() for p in restored.iterdir()})
        self.assertEqual(original, {p.name: p.read_bytes() for p in self.target.iterdir()})
        self.reader.assert_called_once()

    def test_changed_seed_refused(self):
        self.pack()
        (self.base/'frame-0.rgba16').write_bytes(b'x'*256)
        with self.assertRaisesRegex(ValueError, 'source frame changed'):
            self.restore()

    def test_patch_corruption_refused(self):
        self.pack()
        (self.bundle/'0.zst').write_bytes(b'broken')
        with self.assertRaisesRegex(ValueError, 'patch bytes changed'):
            self.restore()

    def test_incomplete_or_traversal_layout_refused(self):
        self.pack()
        path = self.bundle/'archive.json'
        original = json.loads(path.read_bytes())
        changed = json.loads(json.dumps(original))
        changed['files'].pop()
        path.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, 'complete full-room archive'):
            self.restore()
        original['files'][0]['file'] = '../outside'
        path.write_text(json.dumps(original))
        with self.assertRaisesRegex(ValueError, 'exact bounded patch layout'):
            self.restore()

    def test_wrong_baseline_header_refused(self):
        self.pack()
        path = self.base/'capture.json'
        path.write_bytes(path.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError, 'header changed'):
            self.restore()

    def test_patch_symlink_refused(self):
        self.pack()
        target = self.bundle/'0.zst'
        target.rename(self.bundle/'saved.zst')
        target.symlink_to('saved.zst')
        with self.assertRaises((ValueError, OSError)):
            self.restore()


if __name__ == '__main__':
    unittest.main()
