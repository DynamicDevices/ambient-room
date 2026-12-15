# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Synthetic proof admission tests, NOT new numerical or moving-room proof."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).parents[1]
sys.path.insert(0, str(REPO / 'scripts/guest'))
from room_animation_assets import _sha
from room_monitor_cycle import load_monitor_cycle

spec = importlib.util.spec_from_file_location('monitor_cycle_fixtures', REPO / 'scripts/test_finalize_room_monitor_cycle.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class MonitorCycleAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MonitorCycleTests('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        for index in range(320):
            self.fixture.save(index)
        self.result = self.fixture.build()
        self.path = Path(self.result['directory']) / 'cycle.json'
        self.manifest = json.loads(self.path.read_bytes())
        self.kwargs = dict(expected_sha256=self.result['manifest_sha256'],
            baseline_sha256=self.fixture.digest, expected_scene=self.fixture.context['scene_sha256'],
            expected_geometry=self.fixture.context['geometry_sha256'],
            expected_backend=self.fixture.context['backend_sha256'],
            case_ids=tuple(self.fixture.ids), max_metadata_bytes=4 * 1024 * 1024)

    def save_manifest(self):
        self.path.write_text(json.dumps(self.manifest))
        self.kwargs['expected_sha256'] = _sha(self.path.read_bytes())

    def save_phase(self, index, report):
        raw = json.dumps(report).encode()
        (self.path.parent / f'phase-{index}.json').write_bytes(raw)
        self.manifest['phases'][index].update(bytes=len(raw), sha256=_sha(raw))
        self.save_manifest()

    def load(self, **changes):
        return load_monitor_cycle(self.path, **{**self.kwargs, **changes})

    def test_complete_source_bound_cycle_loads_without_starting_native_children(self):
        proof = self.load()
        self.assertEqual(proof.scene_sha256, self.kwargs['expected_scene'])
        self.assertGreater(proof.metadata_bytes, len(self.path.read_bytes()))
        for index in range(320):
            self.assertEqual(proof.phase_index(index / 20), index)
        self.assertEqual(proof.phase_index(16), 0)
        self.assertEqual(proof.phase_index(32.5), 10)
        for cycle in range(1, 5):
            for index in range(320):
                self.assertEqual(proof.phase_index(cycle * 16 + index / 20), index)
        for elapsed, index in ((16.15, 3), (16.4, 8), (16.149, 2), (16.151, 3)):
            self.assertEqual(proof.phase_index(elapsed), index)
        for value in (True, -1, float('nan'), float('inf'), '0'):
            with self.assertRaises(ValueError):
                proof.phase_index(value)

    def test_missing_phase_is_not_a_cycle(self):
        self.manifest['phases'].pop()
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, '320-phase'):
            self.load()

    def test_changed_phase_cannot_be_hidden_by_a_fresh_manifest_hash(self):
        phase = self.path.parent / 'phase-1.json'
        phase.write_bytes(phase.read_bytes() + b' ')
        with self.assertRaises(ValueError):
            self.load()

    def test_duplicate_capture_refuses_even_with_consistent_file_hashes(self):
        report = self.fixture.report(1)
        report['capture_sha256'] = self.fixture.report(0)['capture_sha256']
        self.save_phase(1, report)
        with self.assertRaisesRegex(ValueError, 'distinct phase'):
            self.load()

    def test_failed_or_changed_coefficients_refuse(self):
        for key, value in [('new_phase_references_passed', False),
                           ('new_phase_max_display_error', 2),
                           ('new_phase_cube_max_display_error', 2),
                           ('new_phase_cube_channels_over_1', 1),
                           ('new_phase_cube_max_display_error', True),
                           ('new_phase_cube_channels_over_1', True),
                           ('changed_coefficient_planes', [{'plane': 0}]),
                           ('runtime_phase_guard_unchanged', False), ('phase_index', True)]:
            report = self.fixture.report(1)
            report[key] = value
            self.save_phase(1, report)
            with self.assertRaises(ValueError):
                self.load()

    def test_all_twelve_ordered_heldouts_and_sampling_arrays_are_required(self):
        for mutation in ('missing', 'error', 'geometry'):
            report = self.fixture.report(1)
            if mutation == 'missing':
                report['phase0_predictions'].pop()
            elif mutation == 'error':
                report['phase0_predictions'][0]['channels_over_1'] = 1
            else:
                report['identical_sampling_geometry']['projection'] = False
            self.save_phase(1, report)
            with self.assertRaises(ValueError):
                self.load()

    def test_identity_types_metadata_limit_and_local_path_guards(self):
        for change in ({'expected_scene': 'a' * 64}, {'baseline_sha256': 'b' * 64},
                       {'expected_backend': 'c' * 64}, {'expected_geometry': 'd' * 64},
                       {'max_metadata_bytes': 100}, {'max_metadata_bytes': True}):
            with self.assertRaises(ValueError):
                self.load(**change)
        self.manifest['phases'][1]['file'] = '../phase-1.json'
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, 'phase files'):
            self.load()

    def test_symlink_phase_is_not_admitted(self):
        phase = self.path.parent / 'phase-1.json'
        original = phase.with_name('original-phase-1.json')
        phase.rename(original)
        phase.symlink_to(original)
        with self.assertRaises((ValueError, OSError)):
            self.load()


if __name__ == '__main__':
    unittest.main()
