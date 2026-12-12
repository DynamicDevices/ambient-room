# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

scripts = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0, str(scripts/'guest'))
spec = importlib.util.spec_from_file_location('reference_progress', scripts/'room-motion-reference-progress.py')
progress = importlib.util.module_from_spec(spec)
spec.loader.exec_module(progress)


class ReferenceProgressTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)/'references'
        self.plan = dict(schema=1, motion_manifest_sha256='a'*64, reference_manifest_sha256='b'*64,
            implementation_sha256={'renderer.py': 'c'*64}, phases=[
                dict(index=index, capture_sha256=str(index)*64, case_ids=['heldout']) for index in (0, 1)])
        self.checkpoint = progress.ReferenceProgress(self.root, self.plan)

    def rows(self, index):
        return [dict(index=index, id='heldout', max_display_error=1, pixels_over_1=0)]

    def test_exact_prefix_resumes_and_completed_results_are_reusable(self):
        self.checkpoint.commit(0, self.rows(0))
        recovered = progress.ReferenceProgress(self.root, self.plan)
        self.assertEqual(recovered.completed, [0])
        self.assertFalse(recovered.complete)
        recovered.commit(1, self.rows(1))
        completed = progress.ReferenceProgress(self.root, self.plan)
        self.assertTrue(completed.complete)
        self.assertEqual(completed.comparisons, self.rows(0)+self.rows(1))

    def test_changed_source_reference_or_implementation_plan_is_rejected(self):
        for field in ('motion_manifest_sha256', 'reference_manifest_sha256', 'implementation_sha256', 'phases'):
            changed = copy.deepcopy(self.plan)
            changed[field] = 'changed'
            with self.assertRaises((ValueError, TypeError)):
                progress.ReferenceProgress(self.root, changed)

    def test_reference_backend_or_binary_identity_cannot_reuse_a_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)/'native-references'
            native=copy.deepcopy(self.plan)
            native['reference_renderer']=dict(backend='rust',executable='/explicit/native',native_sha256='d'*64)
            original=progress.ReferenceProgress(root,native)
            original.commit(0,self.rows(0))
            for identity in (None,dict(backend='python'),dict(backend='rust',executable='/explicit/native',native_sha256='e'*64)):
                changed=copy.deepcopy(native)
                if identity is None:del changed['reference_renderer']
                else:changed['reference_renderer']=identity
                with self.subTest(identity=identity),self.assertRaises(ValueError):
                    progress.ReferenceProgress(root,changed)

    def test_missing_cases_and_error_threshold_fail_without_acceptance(self):
        bad = self.rows(0)
        bad[0]['pixels_over_1'] = 1
        with self.assertRaises(ValueError):
            self.checkpoint.commit(0, bad)
        self.assertEqual(self.checkpoint.completed, [])
        self.assertTrue((self.root/'phase-0.json').is_file())
        with self.assertRaises(ValueError):
            progress.ReferenceProgress(self.root, self.plan)

    def test_incomplete_cases_nonintegers_and_duplicate_cases_are_rejected(self):
        phase = self.plan['phases'][0]
        for rows in ([], self.rows(0)*2, ['not a row']):
            with self.assertRaises(ValueError):
                self.checkpoint._validate(phase, dict(index=0, capture_sha256='0'*64, comparisons=rows))
        for field, value in (('max_display_error', True), ('pixels_over_1', 0.0), ('max_display_error', -1), ('max_display_error', 2)):
            rows = self.rows(0)
            rows[0][field] = value
            with self.assertRaises(ValueError):
                self.checkpoint._validate(phase, dict(index=0, capture_sha256='0'*64, comparisons=rows))

    def test_wrong_order_cannot_write_a_receipt(self):
        with self.assertRaises(ValueError):
            self.checkpoint.commit(1, self.rows(1))
        self.assertFalse((self.root/'phase-1.json').exists())
        progress.save_exact(self.root/'phase-1.json', dict(index=1, capture_sha256='1'*64, comparisons=self.rows(1)))
        with self.assertRaises(ValueError):
            progress.ReferenceProgress(self.root, self.plan)

    def test_symlinks_corrupt_receipts_and_conflicting_publication_are_rejected(self):
        self.checkpoint.commit(0, self.rows(0))
        target = self.root/'phase-0.json'
        previous = target.read_bytes()
        target.write_bytes(b'{')
        with self.assertRaises(ValueError):
            progress.ReferenceProgress(self.root, self.plan)
        target.write_bytes(previous)
        alias = self.root.parent/'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            progress.ReferenceProgress(alias, self.plan)
        target.rename(self.root/'saved.json')
        target.symlink_to(self.root/'saved.json')
        with self.assertRaises(ValueError):
            progress.ReferenceProgress(self.root, self.plan)

    def test_interrupted_publication_preserves_previous_phases(self):
        self.checkpoint.commit(0, self.rows(0))
        with patch.object(progress.os, 'link', side_effect=OSError('injected interrupted publication')):
            with self.assertRaises(OSError):
                self.checkpoint.commit(1, self.rows(1))
        recovered = progress.ReferenceProgress(self.root, self.plan)
        self.assertEqual(recovered.completed, [0])
        self.assertFalse((self.root/'phase-1.json').exists())
        recovered.commit(1, self.rows(1))
        self.assertTrue(recovered.complete)

    def test_existing_receipts_are_never_overwritten(self):
        target = self.root/'exact.json'
        progress.save_exact(target, {'value': 1})
        progress.save_exact(target, {'value': 1})
        with self.assertRaises(ValueError):
            progress.save_exact(target, {'value': 2})
        self.assertEqual(json.loads(target.read_bytes()), {'value': 1})


if __name__ == '__main__':
    unittest.main()
