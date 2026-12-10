# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('motion_packer', Path(__file__).resolve().parents[1]/'scripts/pack-room-motion-light-response.py')
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)


class ResumeTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.plan = dict(reference_sha256='a'*64, anchor_sha256='b'*64,
                         phases=[dict(index=26, capture_sha256='c'*64)])
        data = b'bounded encoded test data'
        (self.root/'phase-26.lz4').write_bytes(data)
        phase = dict(schema=1, kind='ambient-room-motion-light-phase', index=26, seconds=1.3,
                     source_capture_sha256='c'*64, payload_file='phase-26.lz4', payload_bytes=len(data), blocks=[])
        payload = json.dumps(phase).encode()
        (self.root/'phase-26.json').write_bytes(payload)
        descriptor = dict(index=26, seconds=1.3, file='phase-26.json', bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        self.completed = [dict(phase=descriptor, payload=packer.file_identity(self.root/'phase-26.lz4'))]
        packer.checkpoint(self.root, self.plan, self.completed)

    def test_exact_saved_candidate_recovers_and_changed_plan_is_rejected(self):
        self.assertEqual(packer.recover(self.root, self.plan), self.completed)
        for field in ('reference_sha256', 'anchor_sha256'):
            changed = copy.deepcopy(self.plan)
            changed[field] = 'f'*64
            with self.assertRaises(ValueError):
                packer.recover(self.root, changed)
        changed = copy.deepcopy(self.plan)
        changed['phases'][0]['capture_sha256'] = 'f'*64
        with self.assertRaises(ValueError):
            packer.recover(self.root, changed)

    def test_corrupt_metadata_and_payload_are_rejected(self):
        for name in ('phase-26.json', 'phase-26.lz4'):
            path = self.root/name
            previous = path.read_bytes()
            path.write_bytes(previous+b'x')
            with self.assertRaises(ValueError):
                packer.recover(self.root, self.plan)
            path.write_bytes(previous)

    def test_symlink_and_published_bundle_are_not_resume_targets(self):
        path = self.root/'phase-26.lz4'
        path.rename(self.root/'other.lz4')
        path.symlink_to(self.root/'other.lz4')
        with self.assertRaises((ValueError, OSError)):
            packer.recover(self.root, self.plan)
        (self.root/'motion.json').write_text('{}')
        with self.assertRaises(ValueError):
            packer.recover(self.root, self.plan)

    def test_exact_commit_preserves_conflicting_existing_output(self):
        target = self.root/'final'
        packer.save_exact(target, b'first')
        packer.save_exact(target, b'first')
        with self.assertRaises(ValueError):
            packer.save_exact(target, b'other')
        self.assertEqual(target.read_bytes(), b'first')

    def test_duplicate_or_out_of_order_saved_phase_is_rejected(self):
        self.completed[0]['phase']['index'] = 25
        packer.checkpoint(self.root, self.plan, self.completed)
        with self.assertRaises(ValueError):
            packer.recover(self.root, self.plan)
