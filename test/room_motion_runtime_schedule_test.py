# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import copy
import hashlib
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
        manifest.update(scene_sha256=hashlib.sha256(
            (scripts.parent/'public/room3d.bundle.js').read_bytes()).hexdigest(), geometry_sha256='b'*64)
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
            response.close.assert_called_once()
            encode.assert_not_called()

    def test_reference_backend_requires_exact_native_file_and_does_not_change_default(self):
        self.assertEqual(runtime.reference_renderer_identity('python',None),({'backend':'python'},None))
        for backend,native in (('other',None),('python',Path('/not-selected')),
                               ('rust',None),('rust',Path('relative'))):
            with self.subTest(backend=backend,native=native),self.assertRaises(ValueError):
                runtime.reference_renderer_identity(backend,native)
        with tempfile.TemporaryDirectory() as temporary:
            binary=Path(temporary)/'native';binary.write_bytes(b'original synthetic executable identity')
            options,identity=runtime.reference_renderer_identity('rust',binary)
            self.assertEqual(options,dict(backend='rust',native_executable=binary))
            self.assertEqual(identity['native_sha256'],hashlib.sha256(binary.read_bytes()).hexdigest())
            linked=Path(temporary)/'linked';linked.symlink_to(binary)
            with self.assertRaises(ValueError):runtime.reference_renderer_identity('rust',linked)

    def test_native_reference_mode_cannot_select_the_older_encoder_diagnostic(self):
        with patch.object(runtime,'_main') as body:
            with self.assertRaisesRegex(ValueError,'reference-only'):
                runtime.main(Path('unused'),Path('unused'),[],None,
                    reference_backend='rust',native_executable=Path('/explicit/native'))
            body.assert_not_called()

    def test_native_identity_drift_is_an_error_and_registered_children_still_close(self):
        with tempfile.TemporaryDirectory() as temporary:
            binary=Path(temporary)/'native';binary.write_bytes(b'original synthetic native identity')
            child=Mock()
            def body(*args,**kwargs):
                kwargs['cleanup'].callback(child.close)
                binary.write_bytes(b'changed during comparison')
                return {'complete':True}
            with patch.object(runtime,'_main',side_effect=body):
                with self.assertRaisesRegex(ValueError,'changed during'):
                    runtime.main(Path('unused'),Path('unused'),[],None,reference_only=True,
                        reference_backend='rust',native_executable=binary)
            child.close.assert_called_once()

    def test_explicit_source_reaches_capture_verifier_without_render_or_encode(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)/'scene.js'
            source.write_bytes(b'corrected runtime fixture source')
            manifest = dict(scene_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                geometry_sha256='b'*64, complete_cycle=False, phases=[dict(index=0, seconds=0)])
            response = Mock()
            with patch.object(runtime, '_read', return_value=json.dumps(manifest).encode()), \
                 patch.object(runtime, 'MotionLightResponse', side_effect=[ValueError('fixture'), response]), \
                 patch.object(runtime.diagnostic, 'read_capture', side_effect=ValueError('capture-stop')) as capture, \
                 patch.object(runtime.subprocess, 'Popen') as encode:
                with self.assertRaisesRegex(ValueError, 'capture-stop'):
                    runtime.main(Path('motion.json'), Path('reference.json'), [Path('capture')],
                                 None, reference_only=True, scene_bundle=source)
                capture.assert_called_once_with(Path('capture'), scene_bundle=source)
                response.render.assert_not_called()
                encode.assert_not_called()

    def test_full_cycle_receipts_cannot_bypass_actual_selected_source(self):
        manifest = self.full()
        manifest.update(scene_sha256='a'*64, geometry_sha256='b'*64)
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)/'wrong.js'
            source.write_bytes(b'wrong source')
            for selection in (None, source):
                with self.subTest(selection=selection), \
                     patch.object(runtime, '_read', return_value=json.dumps(manifest).encode()), \
                     patch.object(runtime, 'MotionLightResponse') as loader, \
                     patch.object(runtime.progress_module, 'ReferenceProgress') as receipts, \
                     patch.object(runtime.subprocess, 'Popen') as encode:
                    with self.assertRaisesRegex(ValueError, 'selected source'):
                        runtime.main(Path('motion.json'), Path('reference.json'),
                            [Path(str(i)) for i in range(320)], Path('audio.mp4'),
                            full_cycle=True, reference_progress=Path('complete-receipts'),
                            scene_bundle=selection)
                    loader.assert_not_called()
                    receipts.assert_not_called()
                    encode.assert_not_called()


if __name__ == '__main__':
    unittest.main()
