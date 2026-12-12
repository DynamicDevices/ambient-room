# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
spec=importlib.util.spec_from_file_location('monitor_lights',Path(__file__).with_name('check-room-monitor-light-response.py'))
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
BINARY=os.environ.get('AMBIENT_NATIVE_COMPOSITOR')


class MonitorLightResponseTests(unittest.TestCase):
    def test_bad_phase_is_rejected_before_source_reads(self):
        for phase in (-1,320,True,1.5,None):
            with self.subTest(phase=phase),self.assertRaisesRegex(ValueError,'exact20Hz phase'):
                checker.check('/nonexistent','/synthetic/native',expected_phase_index=phase)

    def test_nonzero_capture_requires_its_explicit_phase_not_default_admission(self):
        fields=('schema kind synthetic_fixture complete scene_sha256 capture_sha256 graphics seconds values '
            'source_owned_rgba player_source_sha256 uv lod projection transfer rows artwork_scope '
            'continuous_cycle_qualified native_qualified live_acceptance credit recovered_partial_capture rechecked_shared_probes').split()
        manifest=dict.fromkeys(fields)
        manifest.update(schema=1,kind='ambient-room-monitor-light-response-capture',synthetic_fixture=True,
            complete=True,recovered_partial_capture=False,rechecked_shared_probes=False,
            seconds=6,scene_sha256='a'*64,player_source_sha256='a'*64,rows=[])
        with tempfile.TemporaryDirectory() as temporary,patch.object(checker,'source_digest',return_value='a'*64):
            root=Path(temporary);(root/'capture.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'exact source-owned baseline'):
                checker.check(root,'/synthetic/native')
            # Explicit phase only reaches the remaining full qualification;
            # an empty/partial cycle is still not an accepted asset.
            with self.assertRaisesRegex(ValueError,'all28 basis'):
                checker.check(root,'/synthetic/native',expected_phase_index=120)

    def test_exact_basis_and_heldout_case_contract(self):
        from room_monitor_light import MONITOR_HELD_OUT
        rows=checker.sample_contract()
        self.assertEqual(len(rows),40)
        self.assertEqual(sum(row[3] for row in rows),28)
        self.assertEqual(len({row[0] for row in rows}),40)
        self.assertEqual([row[1] for row in rows[-4:]],[15,5,10,3])
        self.assertTrue(all(row[2]=='unknown' for row in rows[-4:]))
        self.assertEqual(tuple(row[:3] for row in rows if not row[3]),MONITOR_HELD_OUT)
        self.assertNotEqual({(row[1],row[2]) for row in rows[:28]},
                            {(row[1],row[2]) for row in rows[28:]})

    def samples(self,pixels):
        return {name:np.full((1,pixels,3),.25+index*.001,np.float32)
                for index,(name,_,_,basis) in enumerate(checker.sample_contract()) if basis}

    def test_packing_preserves_coefficients_and_zero_pads_native_band(self):
        samples=self.samples(1921)
        expected=checker.compile_response(samples)
        planes=checker.packed_planes(samples)
        self.assertEqual(planes.shape,(28,2,1920,3))
        np.testing.assert_array_equal(planes.reshape(28,-1,3)[:,:1921],expected.reshape(28,-1,3))
        self.assertTrue(np.all(planes.reshape(28,-1,3)[:,1921:]==0))
        with self.assertRaises(ValueError):checker.packed_planes(self.samples(1920*32+1))

    def test_asset_digest_and_explicit_size_are_checked(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'asset').write_bytes(b'abc')
            row=dict(file='asset',bytes=3,sha256=checker._sha(b'abc'))
            self.assertEqual(checker.file_bytes(root,row,3),b'abc')
            for changes in ({'file':'../asset'},{'bytes':4},{'sha256':'f'*64}):
                with self.assertRaises(ValueError):checker.file_bytes(root,{**row,**changes},3)

    def test_incomplete_capture_is_not_a_qualified_response(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'capture.json').write_text(json.dumps({'complete':False}))
            with self.assertRaises(ValueError):checker.check(root,'/synthetic/native')

    def test_recovery_requires_explicit_shared_probe_recheck(self):
        fields=('schema kind synthetic_fixture complete scene_sha256 capture_sha256 graphics seconds values '
            'source_owned_rgba player_source_sha256 uv lod projection transfer rows artwork_scope '
            'continuous_cycle_qualified native_qualified live_acceptance credit recovered_partial_capture rechecked_shared_probes').split()
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for recovered,rechecked in ((True,False),(1,True),('true',True),(False,0)):
                manifest=dict.fromkeys(fields)
                manifest.update(recovered_partial_capture=recovered,rechecked_shared_probes=rechecked)
                (root/'capture.json').write_text(json.dumps(manifest))
                with self.subTest(recovered=recovered,rechecked=rechecked),self.assertRaisesRegex(ValueError,'shared-probe recheck'):
                    checker.check(root,'/synthetic/native')

    @unittest.skipUnless(BINARY,'set AMBIENT_NATIVE_COMPOSITOR for real native accumulator')
    def test_native_response_evaluation_matches_independent_double_sum(self):
        planes=checker.packed_planes(self.samples(1921))
        with checker.NativeReferenceBands(BINARY,1.05) as native:
            for mask,color in ((0,'#000000'),(15,'#83c5ff'),(5,'unknown')):
                weights=checker.response_weights(mask,color);active=np.flatnonzero(weights)
                actual=native.accumulate(np.zeros(planes.shape[1:],np.float64),len(active),
                    ((0,0,float(weights[index]),planes[index]) for index in active))
                np.testing.assert_array_equal(actual,checker.reference_sum(planes,weights))
        self.assertEqual(native.process.returncode,0)


if __name__=='__main__':unittest.main()
