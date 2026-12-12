# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Tiny explicit synthetic proof files: identity/refusal tests, not room pixels."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import subprocess
import unittest

import room_motion_lighting_test as fixtures

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('reuse_reference_test_subject',ROOT/'scripts/reuse-room-motion-references.py')
reuse=importlib.util.module_from_spec(spec);spec.loader.exec_module(reuse)


class ReferencePrefixReuseTests(unittest.TestCase):
    def setUp(self):
        fixture=fixtures.MotionLightingTest(methodName='runTest')
        fixture.setUp();self.addCleanup(fixture.doCleanups)
        self.root=fixture.root
        self.source=self.root/'scene.js';self.source.write_bytes(b'original synthetic reference source')
        scene=reuse._sha(self.source.read_bytes())
        fixture.fixture.manifest['scene_sha256']=scene
        fixture.fixture.load(expected_scene=scene).close()
        self.reference=self.root/'response.json'
        reference_sha=reuse._sha(self.reference.read_bytes())
        self.binary=self.root/'native';self.binary.write_bytes(b'synthetic native identity; never executed')
        manifest=copy.deepcopy(fixture.manifest)
        manifest.update(scene_sha256=scene,reference_response_sha256=reference_sha)
        for index in range(3):
            phase=copy.deepcopy(fixture.phase)
            phase.update(index=index,seconds=index/20,payload_file=f'phase-{index}.lz4',
                source_capture_sha256=reuse._sha(f'original capture {index}'.encode()))
            raw=json.dumps(phase).encode()
            (self.root/f'phase-{index}.json').write_bytes(raw)
            (self.root/f'phase-{index}.lz4').write_bytes(fixture.encoded)
            manifest['phases'].append(dict(index=index,seconds=index/20,file=f'phase-{index}.json',
                bytes=len(raw),sha256=reuse._sha(raw)))
        self.new=manifest;self.old=copy.deepcopy(manifest);self.old['phases']=self.old['phases'][:2]
        self.old_path=self.root/'old-motion.json';self.new_path=self.root/'new-motion.json'
        self.old_path.write_text(json.dumps(self.old));self.new_path.write_text(json.dumps(self.new))
        self.old_plan=self.plan(self.old_path,self.old)
        self.new_plan=self.plan(self.new_path,self.new)
        self.old_progress=self.root/'old-proof'
        proof=reuse.progress.ReferenceProgress(self.old_progress,self.old_plan)
        proof.commit(0,[dict(index=0,id=f'held-{index}',max_display_error=0,pixels_over_1=0) for index in range(12)])
        self.new_plan_path=self.root/'new-plan.json';self.new_plan_path.write_text(json.dumps(self.new_plan))
        self.output=self.root/'new-proof'

    def plan(self,path,manifest):
        return dict(schema=1,kind='ambient-room-motion-reference-plan',
            motion_manifest_sha256=reuse._sha(path.read_bytes()),reference_manifest_sha256=manifest['reference_response_sha256'],
            implementation_sha256={name:reuse._sha(file.read_bytes()) for name,file in reuse.IMPLEMENTATION.items()},
            reference_renderer=dict(backend='rust',executable=str(self.binary),native_sha256=reuse._sha(self.binary.read_bytes())),
            phases=[dict(index=row['index'],capture_sha256=reuse._json((self.root/row['file']).read_bytes())['source_capture_sha256'],
                case_ids=[f'held-{index}' for index in range(12)]) for row in manifest['phases']])

    def run_reuse(self):
        return reuse.reuse_prefix(self.old_progress,self.old_path,self.new_path,self.new_plan_path,
            self.reference,self.source,self.binary,self.output)

    def test_exact_prefix_transfers_only_completed_cases_and_records_provenance(self):
        before=(self.old_progress/'phase-0.json').read_bytes()
        result=self.run_reuse()
        self.assertEqual(result['reused_phases'],1);self.assertEqual(result['remaining_phases'],2)
        self.assertEqual(result['reused_reference_cases'],12)
        self.assertFalse(result['comparisons_rerun']);self.assertFalse(result['complete_cycle_qualified'])
        target=reuse.progress.ReferenceProgress(self.output,self.new_plan)
        self.assertEqual(target.completed,[0]);self.assertEqual(len(target.comparisons),12)
        self.assertEqual((self.old_progress/'phase-0.json').read_bytes(),before)
        self.assertEqual((self.output/'phase-0.json').read_bytes(),before)
        self.assertTrue((self.output/'reuse-source.json').is_file())
        self.assertTrue((self.output/'reuse-complete.json').is_file())

    def test_source_reference_native_and_phase_payload_corruption_refused_before_output(self):
        for path in (self.source,self.binary,self.root/'phase-0.lz4',self.root/'plane-0.lz4'):
            with self.subTest(path=path.name):
                original=path.read_bytes();changed=bytearray(original);changed[0]^=1;path.write_bytes(changed)
                with self.assertRaises(ValueError):self.run_reuse()
                self.assertFalse(self.output.exists());path.write_bytes(original)

    def test_changed_context_source_phase_and_plan_are_not_a_reusable_prefix(self):
        for field,value in (('geometry_sha256','f'*64),('scene_sha256','f'*64),('width',7)):
            with self.subTest(field=field):
                changed=copy.deepcopy(self.new);changed[field]=value
                self.new_path.write_text(json.dumps(changed))
                plan=copy.deepcopy(self.new_plan);plan['motion_manifest_sha256']=reuse._sha(self.new_path.read_bytes())
                self.new_plan_path.write_text(json.dumps(plan))
                with self.assertRaises(ValueError):self.run_reuse()
                self.assertFalse(self.output.exists())
        self.new_path.write_text(json.dumps(self.new))
        for field in ('implementation_sha256','reference_renderer','phases'):
            changed=copy.deepcopy(self.new_plan)
            if field=='phases':changed[field][0]['capture_sha256']='f'*64
            elif field=='reference_renderer':changed[field]['native_sha256']='f'*64
            else:changed[field]['room_state.py']='f'*64
            self.new_plan_path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):self.run_reuse()
            self.assertFalse(self.output.exists())

    def test_failed_or_missing_case_receipts_cannot_be_reused(self):
        path=self.old_progress/'phase-0.json';original=path.read_bytes()
        changed=reuse._json(original);changed['comparisons'][0]['max_display_error']=2
        path.write_text(json.dumps(changed))
        with self.assertRaises(ValueError):self.run_reuse()
        self.assertFalse(self.output.exists())
        changed=reuse._json(original);changed['comparisons'].pop();path.write_text(json.dumps(changed))
        with self.assertRaises(ValueError):self.run_reuse()
        self.assertFalse(self.output.exists())

    def test_symlink_payload_and_existing_destination_preserved(self):
        path=self.root/'phase-0.lz4';saved=self.root/'phase-zero-preserved.lz4'
        path.rename(saved);path.symlink_to(saved)
        with self.assertRaises(OSError):self.run_reuse()
        self.assertFalse(self.output.exists());path.unlink();saved.rename(path)
        self.output.mkdir();marker=self.output/'keep';marker.write_text('unrelated saved work')
        with self.assertRaises(ValueError):self.run_reuse()
        self.assertEqual(marker.read_text(),'unrelated saved work')

    def test_actual_cli_reuses_files_without_executing_fixture_native(self):
        command=[sys.executable,str(ROOT/'scripts/reuse-room-motion-references.py')]
        for name,value in (('old-progress',self.old_progress),('old-motion',self.old_path),
                ('new-motion',self.new_path),('new-plan',self.new_plan_path),
                ('reference',self.reference),('source',self.source),('native',self.binary),('output',self.output)):
            command.extend(('--'+name,str(value)))
        result=subprocess.run(command,capture_output=True,text=True,timeout=10,check=True)
        receipt=json.loads(result.stdout)
        self.assertEqual(receipt['reused_phases'],1)
        self.assertFalse(receipt['comparisons_rerun']);self.assertFalse(receipt['live_acceptance'])


if __name__=='__main__':unittest.main()
