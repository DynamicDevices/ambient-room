# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Synthetic metadata packets only, not graphics or runtime admission."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('monitor_cycle_packet',Path(__file__).with_name('finalize-room-monitor-cycle.py'))
cycle=importlib.util.module_from_spec(spec);spec.loader.exec_module(cycle)


class MonitorCycleTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name);self.reports=self.root/'reports';self.reports.mkdir()
        self.parent=self.root/'output';self.parent.mkdir()
        def asset(name,data):
            (self.root/name).write_bytes(data);return dict(file=name,sha256=cycle._sha(data))
        source=b'explicit original synthetic monitor fixture';scene=cycle._sha(source)
        graphics={'renderer':'synthetic fixture only'}
        self.ids=[name for name,_,_ in cycle.MONITOR_HELD_OUT]
        qa=dict(kind='ambient-room-monitor-light-response-check',all_references_passed=True,
            scene_sha256=scene,held_out=[dict(id=name,mask=mask,color=color,max_display_error=0,
                cube_max_display_error=0,cube_channels_over_1=0,channels_over_1=0,native_equals_python=True)
                for name,mask,color in cycle.MONITOR_HELD_OUT])
        qa_raw=json.dumps(qa).encode();(self.root/'qualification.json').write_bytes(qa_raw)
        baseline=dict(schema=1,kind='ambient-room-native-monitor-light-assets',synthetic_fixture=True,
            scene_sha256=scene,geometry_sha256='a'*64,backend_sha256=cycle._sha(json.dumps(graphics,sort_keys=True,separators=(',',':')).encode()),
            graphics=graphics,phase_index=0,wardrobe_pose='open',count=1,packed_width=8,packed_height=1,footprint=[0,0,1,1],
            source=asset('source.js',source),qualification_sha256=cycle._sha(qa_raw),
            arrays={name:asset(name+'.bin',b'synthetic metadata fixture, not runtime array') for name in ('planes',*cycle.GEOMETRY)})
        self.baseline=self.root/'monitor.json';raw=json.dumps(baseline).encode();self.baseline.write_bytes(raw)
        self.digest=cycle._sha(raw);self.context=cycle.baseline_context(self.baseline,self.digest)

    def report(self,index):
        return dict(schema=1,kind='ambient-room-monitor-light-phase-comparison',phase_index=index,
            baseline_manifest_sha256=self.digest,capture_sha256=cycle._sha(f'original capture {index}'.encode()),
            scene_sha256=self.context['scene_sha256'],new_phase_references_passed=True,new_phase_max_display_error=0,
            new_phase_cube_max_display_error=0,new_phase_cube_channels_over_1=0,
            identical_sampling_geometry={name:True for name in cycle.GEOMETRY},coefficient_layout_equal=True,
            changed_coefficient_planes=[],phase0_predictions=[dict(id=name,max_display_error=0,channels_over_1=0) for name in self.ids],
            phase0_prediction_passed=True,runtime_phase_guard_unchanged=True,continuous_cycle_qualified=False,live_acceptance=False)

    def save(self,index,report=None):
        (self.reports/f'phase-{index}.json').write_text(json.dumps(self.report(index) if report is None else report))

    def build(self):return cycle.build_cycle(self.baseline,self.digest,self.reports,self.parent)

    def test_complete_ordered_packet_retains_all_proofs_without_runtime_admission(self):
        for index in range(320):self.save(index)
        result=self.build();self.assertEqual(result['phases'],320);self.assertEqual(result['held_out_cases'],3840)
        self.assertFalse(result['runtime_admission']);self.assertFalse(result['live_acceptance'])
        manifest=json.loads((Path(result['directory'])/'cycle.json').read_text())
        self.assertEqual([row['index'] for row in manifest['phases']],list(range(320)))
        for row in manifest['phases']:
            raw=(Path(result['directory'])/row['file']).read_bytes()
            self.assertEqual(cycle._sha(raw),row['sha256']);self.assertEqual(len(raw),row['bytes'])

    def test_two_matching_poses_are_not_a_cycle(self):
        self.save(0);self.save(120)
        with self.assertRaisesRegex(ValueError,'missing or unsafe asset'):self.build()
        self.assertEqual(list(self.parent.iterdir()),[])

    def test_changed_coefficients_sampling_source_and_failed_pixels_refused(self):
        changes=[{'changed_coefficient_planes':[dict(plane=1,channels=1,max_linear_change=1e-12)]},
            {'coefficient_layout_equal':False},{'scene_sha256':'f'*64},{'baseline_manifest_sha256':'f'*64},
            {'new_phase_max_display_error':2},{'new_phase_references_passed':False},
            {'new_phase_cube_max_display_error':2},{'new_phase_cube_channels_over_1':1},
            {'new_phase_cube_max_display_error':True},{'new_phase_cube_channels_over_1':True},
            {'phase_index':True},{'runtime_phase_guard_unchanged':False}]
        for changed in changes:
            with self.subTest(changed=changed),self.assertRaises(ValueError):
                cycle.validate_phase(json.dumps({**self.report(1),**changed}).encode(),1,self.context)
        report=self.report(1);report['identical_sampling_geometry']['projection']=1
        with self.assertRaises(ValueError):cycle.validate_phase(json.dumps(report).encode(),1,self.context)
        for field in ('new_phase_cube_max_display_error','new_phase_cube_channels_over_1'):
            report=self.report(1);del report[field]
            with self.assertRaises(ValueError):cycle.validate_phase(json.dumps(report).encode(),1,self.context)
        report=self.report(1);report['phase0_predictions'].pop()
        with self.assertRaises(ValueError):cycle.validate_phase(json.dumps(report).encode(),1,self.context)
        report=self.report(1);report['phase0_predictions'][0]['channels_over_1']=1
        with self.assertRaises(ValueError):cycle.validate_phase(json.dumps(report).encode(),1,self.context)

    def test_repeated_capture_provenance_and_symlink_are_not_accepted(self):
        for index in range(320):self.save(index)
        repeated=self.report(7);repeated['capture_sha256']=self.report(0)['capture_sha256'];self.save(7,repeated)
        with self.assertRaisesRegex(ValueError,'distinct phase capture'):self.build()
        self.assertEqual(list(self.parent.iterdir()),[])
        self.save(7);path=self.reports/'phase-7.json';path.rename(self.reports/'saved-seven.json');path.symlink_to(self.reports/'saved-seven.json')
        with self.assertRaisesRegex(ValueError,'missing or unsafe asset'):self.build()
        self.assertEqual(list(self.parent.iterdir()),[])

    def test_actual_baseline_bytes_and_qualification_are_bound(self):
        for path in (self.root/'source.js',self.root/'qualification.json',self.root/'planes.bin'):
            original=path.read_bytes();changed=bytearray(original);changed[0]^=1;path.write_bytes(changed)
            with self.subTest(path=path.name),self.assertRaises(ValueError):self.build()
            self.assertEqual(list(self.parent.iterdir()),[]);path.write_bytes(original)


if __name__=='__main__':unittest.main()
