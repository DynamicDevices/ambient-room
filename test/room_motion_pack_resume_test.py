# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

spec = importlib.util.spec_from_file_location('motion_packer', Path(__file__).resolve().parents[1]/'scripts/pack-room-motion-light-response.py')
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)


class ReferenceStripTest(unittest.TestCase):
    def test_exact_owned_coefficients_signed_zero_and_corruption(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            coefficients = np.arange(28*2*3*3, dtype='<f4').reshape(28, 2, 3, 3)
            planes = []
            for index in range(28):
                raw = coefficients[index].tobytes()
                data = packer.motion.compress_block(raw)
                name = f'plane-{index}.lz4'
                (root/name).write_bytes(data)
                planes.append(dict(file=name, bytes=len(data), blocks=[dict(offset=0,
                    compressed_bytes=len(data), raw_bytes=len(raw),
                    sha256=hashlib.sha256(data).hexdigest())]))
            reference = SimpleNamespace(directory=root, width=3, height=2, _planes=planes,
                                         _workspace=ctypes.create_string_buffer(2*3*3*4+1))
            loaded = packer.read_reference_strip(reference, 0)
            self.assertFalse(loaded.flags.writeable)
            self.assertEqual(loaded.tobytes(), coefficients.tobytes())
            packer.verify_reference_strip(reference, coefficients, 0)
            self.assertEqual(loaded.tobytes(), coefficients.tobytes(), 'decoder reuse cannot alter prior strip')
            changed = coefficients.copy()
            changed[0, 0, 0, 0] = -0.
            with self.assertRaisesRegex(ValueError, 'original anchor'):
                packer.verify_reference_strip(reference, changed, 0)
            data = (root/'plane-5.lz4').read_bytes()
            (root/'plane-5.lz4').write_bytes(bytes([data[0] ^ 1])+data[1:])
            with self.assertRaisesRegex(ValueError, 'block changed'):
                packer.read_reference_strip(reference, 0)


class SceneBindingTest(unittest.TestCase):
    """Exercise source selection before coefficient work, not capture pixels."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bundle = self.root/'candidate.js'
        self.bundle.write_bytes(b'corrected synthetic scene source')
        self.scene = hashlib.sha256(self.bundle.read_bytes()).hexdigest()
        self.anchor, self.phase = self.root/'anchor', self.root/'phase'
        for path in (self.anchor, self.phase):
            path.mkdir()
            (path/'capture.json').write_text('{}')
        self.reference = SimpleNamespace(exposure=1.05, manifest_sha256='a'*64,
                                         geometry_sha256='b'*64)
        self.calls = []

    def capture(self, path, *, verify_files, scene_bundle=None):
        self.assertIs(verify_files, False)
        packer.diagnostic.verify_scene_bundle(self.scene, scene_bundle)
        self.calls.append((path, scene_bundle))
        return dict(case='pets', scene_sha256=self.scene, graphics={}, width=1920,
                    height=1080, exposure=1.05, strip_rows=32,
                    active=[dict(schema=1, channel='wardrobe.door', source='manual-helper', value='open')], rows=[],
                    seconds=0 if path == self.anchor else .05), []

    def invoke(self, **options):
        # Stop after metadata/checkpoint admission: no synthetic pixels pretend
        # to be captured originals or enter the real coefficient compiler.
        ticks = iter((0., 151.))
        with patch.object(packer.diagnostic, 'read_capture', side_effect=self.capture), \
             patch.object(packer, 'IncrementalLightResponse', return_value=self.reference):
            return packer.main(self.root/'reference.json', self.anchor, [self.phase],
                               clock=lambda: next(ticks), **options)

    def test_exact_alternate_bundle_is_checked_for_anchor_and_every_phase(self):
        result = self.invoke(scene_bundle=self.bundle)
        self.assertFalse(result['complete'])
        self.assertEqual(self.calls, [(self.anchor, self.bundle), (self.phase, self.bundle)])
        plan = json.loads((Path(result['directory'])/'packing.json').read_text())
        self.assertEqual(plan['plan']['anchor_sha256'],
                         hashlib.sha256((self.anchor/'capture.json').read_bytes()).hexdigest())

    def test_default_frozen_check_and_wrong_alternate_are_not_bypassed(self):
        for options in ({}, {'scene_bundle': self.root/'wrong.js'}):
            (self.root/'wrong.js').write_bytes(b'unrelated source')
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.invoke(**options)
        self.assertEqual(self.calls, [])
        self.assertEqual(list(self.anchor.glob('motion-light-response-*')), [])

    def test_changed_bundle_before_later_capture_fails_before_candidate_creation(self):
        original = self.capture
        def changed(path, **options):
            if path == self.phase:
                self.bundle.write_bytes(b'changed during metadata admission')
            return original(path, **options)
        self.capture = changed
        with self.assertRaises(ValueError):
            self.invoke(scene_bundle=self.bundle)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(list(self.anchor.glob('motion-light-response-*')), [])

    def test_appendable_main_never_publishes_an_incomplete_cycle_and_skips_saved_phase(self):
        # Toy coefficient work proves compiler control flow, not room pixels.
        with patch.object(packer.diagnostic,'read_capture',side_effect=self.capture), \
             patch.object(packer,'IncrementalLightResponse',return_value=self.reference), \
             patch.object(packer.diagnostic,'capture_strip',return_value={}), \
             patch.object(packer,'compile_response',return_value=np.zeros((28,1,1,3),np.float32)), \
             patch.object(packer,'verify_reference_strip'), \
             patch.object(packer.motion,'roundtrip_strip'):
            initial=packer.main(self.root/'reference.json',self.anchor,[],scene_bundle=self.bundle,
                                clock=lambda:0.,appendable=True)
            destination=Path(initial['directory'])
            self.assertFalse(initial['complete']);self.assertTrue(initial['awaiting_capture'])
            self.assertFalse((destination/'motion.json').exists())
            original=(destination/'phase-0.json').read_bytes()
            extended=packer.main(self.root/'reference.json',self.anchor,[self.phase],destination,
                                 scene_bundle=self.bundle,clock=lambda:0.,appendable=True)
            self.assertFalse(extended['complete']);self.assertTrue(extended['awaiting_capture'])
            self.assertEqual(extended['phases'],2)
            self.assertEqual((destination/'phase-0.json').read_bytes(),original)
            self.assertFalse((destination/'motion.json').exists())
            saved=json.loads((destination/'packing.json').read_text())
            self.assertEqual([row['phase']['index'] for row in saved['completed']],[0,1])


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


class AppendablePlanTest(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.plan=dict(reference_sha256='a'*64,anchor_sha256='b'*64,
                       phases=[dict(index=0,capture_sha256='c'*64)])
        data=b'original test block';(self.root/'phase-0.lz4').write_bytes(data)
        metadata=dict(schema=1,kind='ambient-room-motion-light-phase',index=0,seconds=0,
            source_capture_sha256='c'*64,payload_file='phase-0.lz4',payload_bytes=len(data),blocks=[])
        raw=json.dumps(metadata).encode();(self.root/'phase-0.json').write_bytes(raw)
        self.completed=[dict(phase=dict(index=0,seconds=0,file='phase-0.json',bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest()),payload=packer.file_identity(self.root/'phase-0.lz4'))]
        packer.checkpoint(self.root,self.plan,self.completed)
        self.extended=copy.deepcopy(self.plan)
        self.extended['phases'].append(dict(index=1,capture_sha256='d'*64))

    def test_explicit_append_reuses_exact_older_files_and_commits_new_plan(self):
        before=(self.root/'phase-0.lz4').read_bytes()
        with self.assertRaises(ValueError):packer.recover(self.root,self.extended)
        self.assertEqual(packer.recover(self.root,self.extended,appendable=True),self.completed)
        self.assertEqual((self.root/'phase-0.lz4').read_bytes(),before)
        self.assertEqual(json.loads((self.root/'packing.json').read_text())['plan'],self.extended)

    def test_changed_bindings_gaps_reordering_and_removal_reject(self):
        variants=[]
        for field in ('reference_sha256','anchor_sha256'):
            changed=copy.deepcopy(self.extended);changed[field]='f'*64;variants.append(changed)
        changed=copy.deepcopy(self.extended);changed['phases'][0]['capture_sha256']='f'*64;variants.append(changed)
        for index in (2,True,0):
            changed=copy.deepcopy(self.extended);changed['phases'][1]['index']=index;variants.append(changed)
        changed=copy.deepcopy(self.extended);changed['phases'].reverse();variants.append(changed)
        variants.append({**self.extended,'phases':[]})
        for changed in variants:
            with self.subTest(changed=changed),self.assertRaises(ValueError):
                packer.recover(self.root,changed,appendable=True)
        self.assertEqual(json.loads((self.root/'packing.json').read_text())['plan'],self.plan)

    def test_corruption_stops_extension_before_checkpoint_mutation(self):
        (self.root/'phase-0.lz4').write_bytes(b'changed')
        with self.assertRaises(ValueError):packer.recover(self.root,self.extended,appendable=True)
        self.assertEqual(json.loads((self.root/'packing.json').read_text())['plan'],self.plan)

    def test_finalized_bundle_cannot_be_extended(self):
        (self.root/'motion.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'final bundle'):
            packer.recover(self.root,self.extended,appendable=True)

    def test_existing_contiguous_plan_is_valid_but_boolean_mode_is_strict(self):
        self.assertEqual(packer.recover(self.root,self.plan,appendable=True),self.completed)
        with self.assertRaises(ValueError):packer.recover(self.root,self.plan,appendable=1)
