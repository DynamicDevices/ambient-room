# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
from pathlib import Path
import unittest

SPEC=importlib.util.spec_from_file_location('cube_motion',Path(__file__).parents[1]/'scripts/pack-lamp-cube-motion.py')
packer=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(packer)


class CubeMotionPlanTests(unittest.TestCase):
    def test_partial_needs_explicit_admission(self):
        catalog=dict(complete=False,phases=[dict(index=0),dict(index=25)])
        with self.assertRaises(ValueError):packer.phase_plan(catalog)
        indices,_=packer.phase_plan(catalog,[0,25]);self.assertEqual(indices,[0,25])

    def test_invalid_or_duplicate_plans(self):
        catalog=dict(complete=False,phases=[dict(index=0),dict(index=25)])
        for indices in ([],[25,0],[0,0],[True],[1],[-1]):
            with self.assertRaises(ValueError):packer.phase_plan(catalog,indices)
        with self.assertRaises(ValueError):packer.phase_plan(dict(complete=False,phases=[dict(index=0)]*2),[0])

    def test_complete_ordered_cycle(self):
        indices,_=packer.phase_plan(dict(complete=True,phases=[dict(index=i) for i in range(320)]))
        self.assertEqual(indices,list(range(320)))

    def test_recovery_requires_exact_header_and_phase_plan(self):
        result=dict(schema=6,kind='ambient-room-motion-light-response',phases=[],
                    reference_response_sha256='a'*64,complete_cycle=False)
        saved=dict(result,kind='ambient-room-sparse-motion-light-response',
                   phases=[dict(index=0),dict(index=25)])
        self.assertEqual(packer.recovered_phases(saved,result,[0,25]),saved['phases'])
        for changed in (dict(saved,kind=result['kind']),dict(saved,schema=5),
                        dict(saved,reference_response_sha256='b'*64),
                        dict(saved,complete_cycle=True),dict(saved,extra=True)):
            with self.assertRaises(ValueError):packer.recovered_phases(changed,result,[0,25])
        with self.assertRaises(ValueError):packer.recovered_phases(saved,result,[25])


if __name__=='__main__':unittest.main()
