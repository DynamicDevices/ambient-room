# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

scripts = Path(__file__).resolve().parents[1]/'scripts'
spec = importlib.util.spec_from_file_location('motion_runtime_schedule', scripts/'check-room-motion-light-runtime.py')
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class RuntimeScheduleTest(unittest.TestCase):
    def full(self):
        return dict(complete_cycle=True, phases=[dict(index=i, seconds=i/20) for i in range(320)])

    def test_full_cycle_selects_every_phase_exactly_once(self):
        self.assertEqual(runtime.runtime_phase_indices(self.full(), True), tuple(range(320)))

    def test_two_pose_diagnostic_remains_explicitly_alternating(self):
        manifest = dict(phases=[dict(index=25), dict(index=26)])
        self.assertEqual(runtime.runtime_phase_indices(manifest), (25, 26)*160)
        with self.assertRaises(ValueError):
            runtime.runtime_phase_indices(self.full())

    def test_partial_or_mislabeled_cycles_are_rejected(self):
        for field in ('missing', 'reordered', 'duplicate', 'timestamp', 'boolean', 'fixture'):
            manifest = copy.deepcopy(self.full())
            if field == 'missing': manifest['phases'].pop()
            if field == 'reordered': manifest['phases'].reverse()
            if field == 'duplicate': manifest['phases'][1]['index'] = 0
            if field == 'timestamp': manifest['phases'][1]['seconds'] = .051
            if field == 'boolean': manifest['phases'][0]['index'] = False
            if field == 'fixture': manifest['complete_cycle'] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                runtime.runtime_phase_indices(manifest, True)

    def test_full_cycle_cannot_bypass_saved_reference_requirement(self):
        for kwargs in ({'full_cycle': True}, {'full_cycle': True, 'reference_only': True, 'reference_progress': Path('unused')}):
            with self.assertRaisesRegex(ValueError, 'previously completed'):
                runtime.main(Path('unused'), Path('unused'), [], None, **kwargs)

    def test_incomplete_receipts_stop_before_any_render_or_encode(self):
        manifest = self.full()
        manifest.update(scene_sha256='a'*64, geometry_sha256='b'*64)
        motion_bytes = json.dumps(manifest).encode()
        source_bytes = json.dumps(dict(rows=[dict(id='heldout', basis=False)])).encode()
        response = Mock()
        def read(path, limit):
            return motion_bytes if path.name == 'motion.json' else source_bytes
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(runtime, '_read', side_effect=read), \
                patch.object(runtime, 'MotionLightResponse', side_effect=[ValueError('fixture'), response]), \
                patch.object(runtime.subprocess, 'Popen') as encode:
            with self.assertRaisesRegex(ValueError, 'complete exact-plan'):
                runtime.main(Path('motion.json'), Path('reference.json'),
                    [Path(str(index)) for index in range(320)], Path('audio.mp4'),
                    reference_progress=Path(temporary)/'progress', full_cycle=True)
            response.render.assert_not_called()
            encode.assert_not_called()


if __name__ == '__main__':
    unittest.main()
