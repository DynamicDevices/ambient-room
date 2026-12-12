# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Synthetic ownership/hash/failure tests, not actual archive qualification."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('archive_bridge_check',
    Path(__file__).with_name('check-room-monitor-archive-bridge.py'))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class ArchiveBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.root, self.baseline, self.printing = [self.parent / name for name in ('archive', 'baseline', 'printing')]
        for path in (self.root, self.baseline, self.printing):
            path.mkdir()
            (path / 'keep').write_bytes(b'original')
        header = dict(kind='ambient-room-monitor-light-response-capture', complete=True,
                      synthetic_fixture=True, scene_sha256='a'*64, player_source_sha256='b'*64, seconds=.15)
        raw = json.dumps(header).encode()
        (self.root / 'capture.json').write_bytes(raw)
        self.capture_sha = check.archive._sha(raw)
        raw = json.dumps(dict(capture_sha256=self.capture_sha)).encode()
        (self.root / 'archive.json').write_bytes(raw)
        self.archive_sha = check.archive._sha(raw)
        self.output = self.parent / 'report.json'

    def restore(self, root, baseline, stage):
        restored = stage / 'monitor-restored-owned'
        restored.mkdir()
        (restored / 'temporary').write_bytes(b'recovered')
        return dict(directory=str(restored), files=111, restored_sha256=self.capture_sha)

    def compare(self, printing, restored, source, phase, output):
        output.write_text(json.dumps(dict(music_capture_sha256=self.capture_sha, phase_index=phase,
            runtime_admission=False, continuous_cycle_qualified=False, live_acceptance=False)))
        return dict(report=str(output), phase_index=phase, paired_cases=12, monitor_content_changed=True,
                    outside_linear_changes=0, outside_display_changes=0, runtime_admission=False,
                    continuous_cycle_qualified=False)

    def run_comparison(self, **overrides):
        options = dict(archive_sha256=self.archive_sha, capture_sha256=self.capture_sha)
        options.update(overrides)
        return check.compare_archive(self.root, self.baseline, self.printing, self.parent / 'source.js',
                                     3, self.output, **options)

    def assert_originals_and_no_stage(self):
        for path in (self.root, self.baseline, self.printing):
            self.assertEqual((path / 'keep').read_bytes(), b'original')
        self.assertEqual(list(self.parent.glob('monitor-bridge-stage-*')), [])

    def test_success_preserves_originals_removes_only_owned_stage_and_binds_report(self):
        with patch.object(check.archive, 'restore', side_effect=self.restore), \
             patch.object(check.comparison, 'compare', side_effect=self.compare):
            result = self.run_comparison()
        self.assertEqual(result['restored_files_removed'], 111)
        self.assertEqual(result['report'], str(self.output))
        report = json.loads(self.output.read_text())
        self.assertEqual(report['capture_sha256'], self.capture_sha)
        self.assertEqual(report['archive_sha256'], self.archive_sha)
        self.assertFalse(report['runtime_admission'])
        self.assert_originals_and_no_stage()

    def test_changed_committed_identity_refused_before_recovery(self):
        for overrides in (dict(archive_sha256='a'*64), dict(capture_sha256='b'*64)):
            with patch.object(check.archive, 'restore') as restore, self.assertRaises(ValueError):
                self.run_comparison(**overrides)
            restore.assert_not_called()
        self.assertFalse(self.output.exists())
        self.assert_originals_and_no_stage()

    def test_failed_partial_recovery_cleans_only_owned_stage(self):
        def fail(root, baseline, stage):
            self.restore(root, baseline, stage)
            raise ValueError('controlled restore failure')
        with patch.object(check.archive, 'restore', side_effect=fail), self.assertRaisesRegex(ValueError, 'controlled'):
            self.run_comparison()
        self.assertFalse(self.output.exists())
        self.assert_originals_and_no_stage()

    def test_unowned_restoration_is_never_consumed_or_deleted(self):
        with patch.object(check.archive, 'restore', return_value=dict(directory=str(self.baseline),
                files=111, restored_sha256=self.capture_sha)), \
             patch.object(check.comparison, 'compare') as compare, self.assertRaises(ValueError):
            self.run_comparison()
        compare.assert_not_called()
        self.assert_originals_and_no_stage()

    def test_failed_numerical_comparison_preserves_inputs_and_publishes_nothing(self):
        with patch.object(check.archive, 'restore', side_effect=self.restore), \
             patch.object(check.comparison, 'compare', side_effect=ValueError('bad source')), \
             self.assertRaisesRegex(ValueError, 'bad source'):
            self.run_comparison()
        self.assertFalse(self.output.exists())
        self.assert_originals_and_no_stage()

    def test_input_report_destination_and_symlink_are_refused(self):
        self.output = self.baseline / 'report.json'
        with self.assertRaises(ValueError):
            self.run_comparison()
        self.output = self.parent / 'report.json'
        link = self.parent / 'archive-link'
        link.symlink_to(self.root, target_is_directory=True)
        self.root = link
        with self.assertRaises(ValueError):
            self.run_comparison()
        self.assert_originals_and_no_stage()


if __name__ == '__main__':
    unittest.main()
