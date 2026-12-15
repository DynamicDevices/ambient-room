# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import copy
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).parent


def load(name, file):
    spec = importlib.util.spec_from_file_location(name,ROOT/file)
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


runner = load('qualification_test','qualify-room.py')
smoke = load('smoke_test','smoke-room-video.py')


class QualificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.room = self.root/'room.js';self.room.write_text('room1')
        self.player = self.root/'player.py';self.player.write_text('player1')
        self.plan = dict(schema=1,jobs=[])
        for stage in runner.STAGES:
            inputs = [str(self.room)] if stage in ('targeted','exhaustive') else [str(self.room),str(self.player)]
            cases = sorted(runner.TARGETS) if stage == 'targeted' else [f'phase:{i}' for i in range(320)] if stage == 'exhaustive' else []
            self.plan['jobs'].append(dict(id=stage,stage=stage,argv=[sys.executable,'-c','pass'],
                cwd=str(self.root),env={},inputs=inputs,needs=['exhaustive'] if stage == 'final' else [],
                cases=cases,outputs=['result.json'],timeout_seconds=10))
        self.calls = []

    def execute(self,job,directory,seconds):
        self.calls.append(job['id'])
        (directory/'result.json').write_text(json.dumps(dict(complete=True,job=job['id'])))

    def run_plan(self,executor=None,plan=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return runner.run(plan or self.plan,self.root/'cache',time.time()+60,executor=executor or self.execute)

    def test_orders_all_stages_then_reuses_only_verified_outputs(self):
        first = self.run_plan()
        self.assertEqual(self.calls,list(runner.STAGES))
        self.calls.clear();second = self.run_plan()
        self.assertEqual(self.calls,[])
        self.assertEqual(first,second)

    def test_failed_smoke_prevents_every_expensive_stage(self):
        def fail(job,directory,seconds):
            if job['stage'] == 'smoke':
                raise RuntimeError('real video failed')
            self.execute(job,directory,seconds)
        with self.assertRaises(RuntimeError):self.run_plan(executor=fail)
        self.assertEqual(self.calls,['preflight'])
        self.assertEqual(len(list((self.root/'cache').glob('*/failure.json'))),1)

    def test_player_change_does_not_repeat_unrelated_room_proof(self):
        self.run_plan();self.calls.clear()
        self.player.write_text('player2')
        self.run_plan()
        self.assertEqual(self.calls,['preflight','smoke','final'])

    def test_scene_change_invalidates_room_and_dependent_final(self):
        self.run_plan();self.calls.clear()
        self.room.write_text('room2')
        self.run_plan()
        self.assertEqual(self.calls,list(runner.STAGES))

    def test_missing_or_corrupt_output_is_not_a_pass_and_original_is_retained(self):
        first = self.run_plan();self.calls.clear()
        original = Path(first['exhaustive']['directory'])/'result.json'
        original.write_text('corrupt')
        self.run_plan()
        self.assertEqual(self.calls,['exhaustive'])
        self.assertEqual(original.read_text(),'corrupt')

    def test_changed_producer_output_invalidates_downstream_even_with_same_job_key(self):
        first = self.run_plan();self.calls.clear()
        (Path(first['exhaustive']['directory'])/'result.json').unlink()
        def changed(job,directory,seconds):
            self.execute(job,directory,seconds)
            if job['id']=='exhaustive':(directory/'result.json').write_text('new actual proof')
        self.run_plan(executor=changed)
        self.assertEqual(self.calls,['exhaustive','final'])

    def test_output_references_resolve_only_declared_verified_dependencies(self):
        self.plan['jobs'][4]['argv'].append('{need:exhaustive:result.json}')
        def checking(job,directory,seconds):
            if job['id']=='final':self.assertTrue(Path(job['argv'][-1]).is_file())
            self.execute(job,directory,seconds)
        self.run_plan(executor=checking)

    def test_changed_during_run_does_not_publish_success(self):
        def mutate(job,directory,seconds):
            self.execute(job,directory,seconds)
            self.player.write_text('changed')
        with self.assertRaisesRegex(ValueError,'inputs changed'):
            self.run_plan(executor=mutate)
        self.assertFalse(list((self.root/'cache').glob('*/receipt.json')))

    def test_cases_and_stage_order_cannot_silently_drop_final_coverage(self):
        for change in ('order','targeted','full','missing'):
            plan = copy.deepcopy(self.plan)
            if change == 'order':plan['jobs'][0],plan['jobs'][1] = plan['jobs'][1],plan['jobs'][0]
            if change == 'targeted':plan['jobs'][2]['cases'].remove('track-change')
            if change == 'full':plan['jobs'][3]['cases'].remove('phase:319')
            if change == 'missing':plan['jobs'].pop()
            with self.subTest(change=change),self.assertRaises(ValueError):runner.validate(plan)

    def test_expired_deadline_does_not_launch(self):
        with self.assertRaises(TimeoutError):runner.run(self.plan,self.root/'cache',time.time()-1,executor=self.execute)
        self.assertEqual(self.calls,[])

    def test_nonfinite_deadline_does_not_launch(self):
        for deadline in (float('nan'),float('inf'),float('-inf')):
            with self.subTest(deadline=deadline), self.assertRaises(ValueError):
                runner.run(self.plan,self.root/'cache',deadline,executor=self.execute)
        self.assertEqual(self.calls,[])
        self.assertFalse((self.root/'cache').exists())

    def test_consumer_cannot_mutate_dependency_and_publish_success(self):
        first = self.run_plan()
        # Invalidate just the consumer so its producer comes from cache.
        self.plan['jobs'][-1]['argv'].append('changed consumer')
        def mutate(job,directory,seconds):
            self.execute(job,directory,seconds)
            if job['id'] == 'final':
                (Path(first['exhaustive']['directory'])/'result.json').write_text('mutated')
        with self.assertRaisesRegex(ValueError,'dependency outputs changed'):
            self.run_plan(executor=mutate)
        failures = list((self.root/'cache').glob('*/failure.json'))
        self.assertEqual(len(failures),1)
        self.assertFalse((failures[0].parent/'receipt.json').exists())

    def test_malformed_cache_receipts_are_preserved_misses(self):
        first = self.run_plan()
        original = Path(first['preflight']['directory'])/'receipt.json'
        good = json.loads(original.read_text())
        for malformed in ([],dict(good,outputs=['result.json']),dict(good,outputs={'result.json': []})):
            with self.subTest(malformed=malformed):
                original.write_text(json.dumps(malformed))
                self.assertIsNone(runner.cached(original.parent,good['key'],['result.json']))
                self.assertEqual(json.loads(original.read_text()),malformed)

    def test_dependency_changes_are_transitive_but_ordering_is_not(self):
        self.plan['jobs'][3]['needs'] = ['targeted']
        self.run_plan();self.calls.clear()
        self.plan['jobs'][2]['argv'].append('changed-compare')
        self.run_plan()
        self.assertEqual(self.calls,['targeted','exhaustive','final'])

    def test_real_child_timeout_is_saved_and_blocks_later_jobs(self):
        self.plan['jobs'][0]['argv'] = [sys.executable,'-c','import time; time.sleep(20)']
        self.plan['jobs'][0]['timeout_seconds'] = 1
        with self.assertRaises(subprocess.TimeoutExpired):self.run_plan(executor=runner.execute)
        self.assertEqual(len(list((self.root/'cache').glob('*/failure.json'))),1)
        self.assertFalse(list((self.root/'cache').glob('*/receipt.json')))

    def test_symlink_input_or_output_cannot_qualify(self):
        self.room.unlink();self.room.symlink_to(self.player)
        with self.assertRaises(ValueError):self.run_plan()

    def test_output_path_traversal_and_missing_inputs_refused(self):
        for output in ('../escape','/absolute'):
            plan = copy.deepcopy(self.plan);plan['jobs'][0]['outputs'] = [output]
            with self.assertRaises(ValueError):runner.validate(plan)
        self.player.unlink()
        with self.assertRaises(ValueError):self.run_plan()


class SmokeDecodeTests(unittest.TestCase):
    def test_native_dimensions_default_and_explicit_contract(self):
        args = ['--room-config','/config','--native-executable','/native',
                '--everyday-playlist','/everyday','--christmas-playlist','/christmas']
        options = smoke.native_options(args)
        self.assertEqual((options.width,options.height),(1920,1080))
        options = smoke.native_options(args+['--width=1920','--height','1080'])
        self.assertEqual((options.width,options.height),(1920,1080))
        with self.assertRaises(ValueError):smoke.native_options(args+['--width','2560'])

    def test_existing_media_receipt_and_dangling_symlinks_refused_before_loading(self):
        for name in ('smoke.flv','smoke.json'):
            for symlink in (False,True):
                with self.subTest(name=name,symlink=symlink),tempfile.TemporaryDirectory() as value:
                    root = Path(value)
                    if symlink:(root/name).symlink_to(root/'absent')
                    else:(root/name).write_text('preserve')
                    with patch.object(smoke.importlib.util,'spec_from_file_location') as loader:
                        with self.assertRaisesRegex(ValueError,'outputs already exist'):
                            smoke.run(root,4,[])
                        loader.assert_not_called()

    def test_no_holding_or_missing_player_render_including_frame_zero(self):
        rows = [dict(index=i,state='room',artwork_second=i//20,player_region_renders=1)
                for i in range(80)]
        smoke.validate_frames(rows,4)
        for index in (0,1,79):
            bad = copy.deepcopy(rows);bad[index]['state']='holding'
            with self.assertRaisesRegex(ValueError,'holding'):smoke.validate_frames(bad,4)
            bad = copy.deepcopy(rows);bad[index]['player_region_renders']=0
            with self.assertRaisesRegex(ValueError,'actual prepared player'):smoke.validate_frames(bad,4)

    def test_player_startup_uses_produced_pcm_without_consuming_writer_sources(self):
        import hashlib
        import wave
        sys.path.insert(0,str(smoke.GUEST))
        from room_playlist_audio import PlaylistAudioSource
        from room_seasonal_audio import SeasonalAudioSource
        with tempfile.TemporaryDirectory() as value:
            directory = Path(value)
            path = directory/'playlist.wav'
            with wave.open(str(path),'wb') as audio:
                audio.setparams((2,2,48000,0,'NONE','not compressed'))
                audio.writeframes(b'\x01\x00\x02\x00'*96000)
            manifest = dict(schema=1,sampleRate=48000,channels=2,frames=96000,
                            wavSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            tracks=[dict(id='track',title='Test',startFrame=0,frames=96000)])
            (directory/'playlist.json').write_text(json.dumps(manifest))
            runtime = Mock()
            opened = []
            def source(*args):
                result = PlaylistAudioSource(*args);opened.append(result);return result
            writer_source = PlaylistAudioSource(path,manifest)
            try:
                with patch('room_playlist_audio.PlaylistAudioSource',side_effect=source):
                    # Preserve isinstance checks in the audio source module.
                    smoke.prime_player(runtime,{'schema':1,'records':[]},time.time()*1000,0,
                                       (directory,directory),10)
                self.assertEqual(writer_source.position,0)
            finally:writer_source.close()
            self.assertEqual(len(opened),2)
            self.assertTrue(all(source.closed and source.position == 1024 for source in opened))
            playback = runtime.prime_with_playback.call_args.args[3]
            self.assertEqual(playback['samplePosition'],0)
            self.assertEqual(playback['elapsedSeconds'],0)
            self.assertEqual(playback['tracks'][playback['index']]['title'],'Test')

    def test_live_and_clock_overrides_are_refused_before_importing_runtime(self):
        with tempfile.TemporaryDirectory() as root:
            for flag in ('--mqtt-config','--test-output','--unpaced','--assets'):
                with self.subTest(flag=flag),self.assertRaises(ValueError):
                    smoke.run(Path(root),4,[flag+'=forbidden'])

    def media(self,path,*,moving=True,sound=True):
        import av
        import numpy as np
        from fractions import Fraction
        # Real codec round trip; synthetic fixture, NOT actual-room acceptance.
        with av.open(str(path),'w',format='flv') as container:
            video = container.add_stream('libx264',rate=20)
            video.codec_context.width=1920;video.codec_context.height=1080;video.codec_context.pix_fmt='yuv420p'
            video.codec_context.thread_count=1
            video.codec_context.options={'preset':'ultrafast','crf':'30'}
            audio = container.add_stream('aac',rate=48000);audio.codec_context.layout='stereo'
            audio.codec_context.thread_count=1
            for index in range(80):
                rgb=np.full((1080,1920,3),40+(index%150 if moving else 0),np.uint8)
                frame=av.VideoFrame.from_ndarray(rgb,format='rgb24');frame.pts=index;frame.time_base=Fraction(1,20)
                for packet in video.encode(frame):container.mux(packet)
            for sample in range(0,4*48000,1024):
                n=min(1024,4*48000-sample)
                signal=np.sin((sample+np.arange(n))*2*np.pi*440/48000)*(.1 if sound else 0)
                pcm=np.stack((signal,signal*.7)).astype(np.float32)
                frame=av.AudioFrame.from_ndarray(pcm,format='fltp',layout='stereo')
                frame.sample_rate=48000;frame.pts=sample;frame.time_base=Fraction(1,48000)
                for packet in audio.encode(frame):container.mux(packet)
            for stream in (video,audio):
                for packet in stream.encode():container.mux(packet)

    def test_actual_h264_stereo_aac_decode_and_clock_checks(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'real.flv';self.media(path)
            result=smoke.decode(path,4)
            self.assertEqual(result['video_frames'],80)
            self.assertGreater(result['distinct_decoded_frames'],1)
            self.assertTrue(all(v>0 for v in result['stereo_peaks']))

    def test_frozen_or_silent_encoded_media_does_not_pass(self):
        for moving,sound in ((False,True),(True,False)):
            with self.subTest(moving=moving,sound=sound),tempfile.TemporaryDirectory() as root:
                path=Path(root)/'bad.flv';self.media(path,moving=moving,sound=sound)
                with self.assertRaises(ValueError):smoke.decode(path,4)


if __name__ == '__main__':unittest.main()
