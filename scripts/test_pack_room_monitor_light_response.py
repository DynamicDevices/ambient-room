# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parents[1]/'test'))
from test_room_motion_renderer import observation
spec=importlib.util.spec_from_file_location('pack_monitor_light',Path(__file__).with_name('pack-room-monitor-light-response.py'))
packer=importlib.util.module_from_spec(spec);spec.loader.exec_module(packer)


class MonitorLightPackTests(unittest.TestCase):
    def test_bad_arguments_are_refused_before_any_qualification_or_output(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(packer.checker,'check') as checker:
            root=Path(temporary)
            for executable,allowance in ((None,1024),('relative',1024),('/synthetic/native',True),('/synthetic/native',0)):
                with self.assertRaises(ValueError):packer.pack(root,root,executable,max_asset_bytes=allowance)
            checker.assert_not_called();self.assertEqual(list(root.iterdir()),[])

    def test_failed_qualification_does_not_create_a_package(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(packer.checker,'check',
                return_value={'all_references_passed':False}):
            root=Path(temporary)
            with self.assertRaisesRegex(ValueError,'passing native monitor qualification'):
                packer.pack(root,root,'/synthetic/native',max_asset_bytes=1024)
            self.assertEqual(list(root.iterdir()),[])

    def test_synthetic_observations_require_all_inputs_and_no_supplied_freshness(self):
        values=[{k:v for k,v in observation(channel,'unknown').items()
            if k not in ('observed_at','expires_at')} for channel in packer.VALUES]
        snapshot=packer.synthetic_snapshot(values)
        self.assertEqual(len(snapshot['records']),18)
        for rows in (values[:-1],values+[values[0]],[{**values[0],'expires_at':999},*values[1:]]):
            with self.assertRaises(ValueError):packer.synthetic_snapshot(rows)


if __name__=='__main__':unittest.main()
