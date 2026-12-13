# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,MagicMock

import numpy as np

spec=importlib.util.spec_from_file_location('compare_monitor_phase',Path(__file__).with_name('compare-room-monitor-light-phase.py'))
comparison=importlib.util.module_from_spec(spec);spec.loader.exec_module(comparison)


class MonitorPhaseComparisonTests(unittest.TestCase):
    def test_cube_metrics_are_propagated_without_spherical_substitution(self):
        # Numerical work is deliberately mocked: this tests report propagation,
        # including a failing cube despite a zero spherical residual.
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);path=root/'monitor.json'
            graphics={'renderer':'synthetic report fixture'}
            baseline=dict(scene_sha256='a'*64,backend_sha256=comparison._sha(
                json.dumps(graphics,sort_keys=True,separators=(',',':')).encode()),
                geometry_sha256='b'*64,wardrobe_pose='open')
            raw=json.dumps(baseline).encode();path.write_bytes(raw)
            (root/'capture.json').write_text(json.dumps(dict(graphics=graphics,values=[],rows=[],source_owned_rgba={})))
            arrays={name:np.zeros(1,'<f4') for name in ('u','v','lod','transfer','x','y','projection')}
            arrays['planes']=np.zeros((28,1,1,3),'<f4')
            region=MagicMock();region.arrays=arrays;region.__enter__.return_value=region
            measured=dict(scene_sha256='a'*64,capture_sha256='c'*64,all_references_passed=False,
                held_out=[dict(max_display_error=0,cube_max_display_error=2,cube_channels_over_1=3),
                          dict(max_display_error=0,cube_max_display_error=1,cube_channels_over_1=0)],
                _assets={name:value.tobytes() for name,value in arrays.items()})
            with patch.object(comparison.packer.checker,'check',return_value=measured),\
                    patch.object(comparison.packer.checker,'file_bytes',return_value=bytes(640*360*4)),\
                    patch.object(comparison.packer,'synthetic_snapshot',return_value={}),\
                    patch.object(comparison,'response_key',return_value='b'*64),\
                    patch.object(comparison,'load_monitor_light',return_value=region),\
                    patch.object(comparison,'DisplayTransform'):
                result=comparison.compare(path,root,120,comparison._sha(raw),'/synthetic/native',1024)
            self.assertEqual(result['new_phase_max_display_error'],0)
            self.assertEqual(result['new_phase_cube_max_display_error'],2)
            self.assertEqual(result['new_phase_cube_channels_over_1'],3)
            self.assertFalse(result['new_phase_references_passed'])

    def test_baseline_digest_is_checked_before_qualification(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(comparison.packer.checker,'check') as checker:
            path=Path(temporary)/'monitor.json';path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'pinned baseline'):
                comparison.compare(path,temporary,120,'a'*64,'/synthetic/native',1024)
            checker.assert_not_called()

    def test_new_pose_requires_full_explicit_phase_qualification(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(comparison.packer.checker,'check',
                side_effect=ValueError('new pose not qualified')) as checker:
            path=Path(temporary)/'monitor.json';raw=b'{}';path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,'new pose not qualified'):
                comparison.compare(path,temporary,120,comparison._sha(raw),'/synthetic/native',1024)
            checker.assert_called_once_with(Path(temporary),'/synthetic/native',collect_assets=True,expected_phase_index=120)


if __name__=='__main__':unittest.main()
