# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('compare_monitor_phase',Path(__file__).with_name('compare-room-monitor-light-phase.py'))
comparison=importlib.util.module_from_spec(spec);spec.loader.exec_module(comparison)


class MonitorPhaseComparisonTests(unittest.TestCase):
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
