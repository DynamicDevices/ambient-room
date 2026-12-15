# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar; h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Real saved-provenance checks; no checker/native mocks or graphics claim."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'guest'))
from room_animation_assets import _sha
from room_monitor_projection_proof import sampling_projection

spec=importlib.util.spec_from_file_location('real_sampling_checker',Path(__file__).with_name('check-room-monitor-sampling.py'))
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)


class ProjectionProofTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.original=np.full((48,74,4),.25,dtype='<f4');self.original[:,:,3]=1
        self.corrected=self.original.copy();self.corrected[:,:,3]=.25
        (self.root/'projection-original.weights32').write_bytes(self.original.tobytes())
        (self.root/'projection.weights32').write_bytes(self.corrected.tobytes())
        self.plan=dict(file='projection.weights32',sha256=_sha(self.corrected.tobytes()),x=468,y=530,width=74,height=48,face=1,
            derivation=dict(method='bilinear-partition-of-unity-fourth-weight',
                original_file='projection-original.weights32',original_sha256=_sha(self.original.tobytes())))

    def check(self,plan):
        manifest=dict(kind='ambient-room-monitor-sampling-experiment',complete=True,synthetic_fixture=True,
            width=1024,height=1024,face=1,projection=plan)
        (self.root/'sampling.json').write_text(json.dumps(manifest))
        # No source/cube files exist: rejection must be the production provenance
        # gate, not a patched checker or a later unavailable texture/reference.
        return checker.check(self.root)

    def test_exact_original_derivation_is_accepted(self):
        self.assertEqual(sampling_projection(self.root,self.plan),self.corrected.tobytes())

    def test_production_checker_refuses_missing_or_altered_provenance(self):
        missing=copy.deepcopy(self.plan);del missing['derivation']
        variants=[missing]
        for field,value in [('method','four-measured-channels'),('original_sha256','f'*64),
                            ('original_file','../projection-original.weights32')]:
            plan=copy.deepcopy(self.plan);plan['derivation'][field]=value;variants.append(plan)
        for plan in variants:
            with self.subTest(plan=plan),self.assertRaises(ValueError):self.check(plan)

    def test_missing_original_symlink_and_rehashed_invalid_partition_are_refused(self):
        path=self.root/'projection-original.weights32';path.unlink()
        with self.assertRaises(ValueError):self.check(self.plan)
        other=self.root/'other';other.write_bytes(self.original.tobytes());path.symlink_to(other)
        with self.assertRaises(ValueError):self.check(self.plan)
        path.unlink();altered=self.original.copy();altered[0,0,0]=.5;path.write_bytes(altered.tobytes())
        plan=copy.deepcopy(self.plan);plan['derivation']['original_sha256']=_sha(altered.tobytes())
        with self.assertRaisesRegex(ValueError,'projection partition'):self.check(plan)

    def test_rehashed_corrected_bytes_cannot_replace_the_derivation(self):
        altered=self.corrected.copy();altered[0,0,3]=.5
        (self.root/'projection.weights32').write_bytes(altered.tobytes())
        plan=copy.deepcopy(self.plan);plan['sha256']=_sha(altered.tobytes())
        with self.assertRaisesRegex(ValueError,'projection partition'):self.check(plan)


if __name__=='__main__':unittest.main()
