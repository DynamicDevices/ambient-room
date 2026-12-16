# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Exercise the actual writer loop with fake codecs, not encode/decode proof."""
from fractions import Fraction
import contextlib
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
import sys
import time
import unittest
from unittest.mock import patch

GUEST = Path(__file__).parents[1] / 'scripts/guest'
sys.path.insert(0, str(GUEST))


class Packet:
    def __init__(self, raw):
        self.kind = 'audio'
        self.raw = raw


class Output:
    def __init__(self):
        self.written = []
        self.started = self.closed = False
        self.fail_mux = False

    def add_stream(self, *args, **kwargs):
        if 'template' in kwargs:
            return SimpleNamespace(kind='audio')
        if args and args[0]=='aac':
            def encode_audio(frame=None):
                if frame is None:return []
                packet=Packet(b'pcm-fixture');packet.pts=frame.pts
                return [packet]
            self.audio=SimpleNamespace(codec_context=SimpleNamespace(),encode=encode_audio)
            return self.audio
        def encode(frame=None):
            return [] if frame is None else [SimpleNamespace(kind='video', label=frame.label, pts=frame.pts)]
        self.video = SimpleNamespace(codec_context=SimpleNamespace(), encode=encode)
        return self.video

    def start_encoding(self):
        self.started = True

    def mux(self, packet):
        if self.fail_mux:
            raise RuntimeError('synthetic mux failure')
        self.written.append((packet.kind, getattr(packet, 'label', None), packet.pts))

    def close(self):
        self.closed = True


class Reader:
    streams = SimpleNamespace(audio=[SimpleNamespace()])
    def __enter__(self):
        return self
    def __exit__(self, *_):
        pass


class WriterHoldingTests(unittest.TestCase):
    def setUp(self):
        self.output = Output()
        self.open_calls = []
        def open_av(target, *args, **kwargs):
            self.open_calls.append((str(target), kwargs))
            return self.output if kwargs.get('mode') == 'w' else Reader()
        fake_av = SimpleNamespace(open=open_av, Packet=Packet)
        spec = importlib.util.spec_from_file_location('tested_twin_writer', GUEST / 'stream-twin.py')
        self.twin = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'av': fake_av}):
            spec.loader.exec_module(self.twin)
        self.frames = {state: SimpleNamespace(label='room-' + state) for state in self.twin.STATES}
        self.twin.load_frames = lambda _, **dimensions: self.frames
        self.twin.load_holding_frame = lambda path, **dimensions: SimpleNamespace(label=str(path))
        # Five equal audio/video slots per quarter-second; codec data is fake.
        self.twin.audio_layout = lambda _: ([(b'fixture', 0, 0, 1, Fraction(1, 20))], 0, Fraction(1, 20))

    def encode(self, snapshot=lambda _: 'on', **options):
        return self.twin.encode_twin(Path('media'), Path('assets'), Path('output'),
            time.time() + 30, snapshot, seconds=.25, paced=False, **options)

    def test_modern_audio_template_api(self):
        templates = []
        def modern(template):
            templates.append(template)
            return SimpleNamespace(kind='audio')
        self.output.add_stream_from_template = modern
        result = self.encode()
        self.assertEqual(templates, [Reader.streams.audio[0]])
        self.assertEqual(self.output.video.options['preset'], 'superfast')
        self.assertEqual(self.output.video.codec_context.thread_count, 2)
        self.assertEqual(result['video_frames'], 5)
        self.assertTrue(self.output.closed)

    def test_legacy_audio_template_api(self):
        templates = []
        original = self.output.add_stream
        def legacy(*args, **kwargs):
            if 'template' in kwargs:
                templates.append(kwargs['template'])
            return original(*args, **kwargs)
        self.output.add_stream = legacy
        self.encode()
        self.assertEqual(templates, [Reader.streams.audio[0]])

    def test_modern_audio_template_failure_does_not_fall_back(self):
        def failed(template):
            raise RuntimeError('synthetic template failure')
        self.output.add_stream_from_template = failed
        with self.assertRaisesRegex(RuntimeError, 'synthetic template failure'):
            self.encode()
        self.assertTrue(self.output.closed)
        self.assertFalse(self.output.started)

    def assert_lag_diagnostic(self, phase):
        clock = [0.]
        log = io.StringIO()
        def delayed(function):
            def invoke(*args, **kwargs):
                result = function(*args, **kwargs)
                clock[0] += 3.
                return result
            return invoke
        snapshot = delayed(lambda _: 'on') if phase == 'video-prepare' else lambda _: 'on'
        original_add = self.output.add_stream
        if phase == 'write':
            self.output.mux = delayed(self.output.mux)
        if phase == 'video-encode':
            def add(*args, **kwargs):
                stream = original_add(*args, **kwargs)
                if getattr(stream, 'kind', None) != 'audio':
                    stream.encode = delayed(stream.encode)
                return stream
            self.output.add_stream = add
        with patch.object(self.twin.time, 'monotonic', side_effect=lambda: clock[0]), \
                contextlib.redirect_stdout(log):
            with self.assertRaisesRegex(RuntimeError, '^encoder cannot sustain real time$'):
                self.twin.encode_twin(Path('media'), Path('assets'), Path('private-target'),
                    time.time() + 30, snapshot, seconds=.25, paced=True)
        line = log.getvalue()
        self.assertRegex(line, '^pacing-failed slowest_phase=' + phase
                         + r' phase_ms=3000 lag_ms=\d+\n$')
        self.assertNotIn('private-target', line)
        self.assertTrue(self.output.closed)

    def test_write_stall_has_safe_timing_diagnostic_and_still_stops(self):
        self.assert_lag_diagnostic('write')

    def test_encode_stall_is_distinguished_from_write_stall(self):
        self.assert_lag_diagnostic('video-encode')

    def test_frame_preparation_stall_is_distinguished_from_encode(self):
        self.assert_lag_diagnostic('video-prepare')

    def test_pacing_probe_keeps_exact_guard_boundary_and_success_silent(self):
        log = io.StringIO()
        probe = self.twin.PacingProbe(True)
        with contextlib.redirect_stdout(log):
            probe.check(2.)
        self.assertEqual(log.getvalue(), '')
        with contextlib.redirect_stdout(log):
            with self.assertRaisesRegex(RuntimeError, '^encoder cannot sustain real time$'):
                probe.check(2.001)
        self.assertEqual(log.getvalue(),
            'pacing-failed slowest_phase=unmeasured phase_ms=0 lag_ms=2001\n')

    def test_pacing_probe_never_prints_callable_errors_or_arguments(self):
        log = io.StringIO()
        probe = self.twin.PacingProbe(True)
        def fail(secret):
            raise RuntimeError(secret)
        with contextlib.redirect_stdout(log):
            with self.assertRaises(RuntimeError):
                probe.run('write', fail, 'synthetic-private-url')
        self.assertEqual(log.getvalue(), '')
        with self.assertRaises(ValueError):
            probe.run('synthetic-private-url', lambda: self.fail('invalid phase ran'))

    def test_optional_pcm_path_keeps_one_encoder_and_monotonic_audio_clock(self):
        import numpy as np
        from room_seasonal_audio import SeasonalAudioSource,RATE
        source=SeasonalAudioSource(np.zeros(RATE,dtype=np.int16),np.ones(RATE,dtype=np.int16),
                                   lambda:{'schema':1,'records':[]})
        self.twin.av.AudioFrame=SimpleNamespace(from_ndarray=lambda *args,**kwargs:SimpleNamespace())
        self.twin.audio_layout=lambda _:self.fail('PCM candidate must not read legacy AAC packets')
        result=self.encode(audio_source=source)
        audio=[packet for packet in self.output.written if packet[0]=='audio']
        self.assertEqual([packet[2] for packet in audio],list(range(0,12000,1024)))
        self.assertEqual(result['video_frames'],5)
        self.assertTrue(self.output.started and self.output.closed)
        self.assertEqual(len([call for call in self.open_calls if call[1].get('mode')=='w']),1)

    def test_actual_writer_delivers_exact_pcm_snapshots_to_frame_provider(self):
        import datetime
        import numpy as np
        from room_seasonal_audio import SeasonalAudioSource, RATE
        from room_audio_clock_frames import AudioClockFrameSource
        from room_frame_source import RoomFrameSource
        from room_state import VALUES, source as room_source
        source = SeasonalAudioSource(np.zeros(RATE, dtype=np.int16), np.ones(RATE, dtype=np.int16),
                                     lambda: {'schema': 1, 'records': []})
        received = []
        now = int(time.time() * 1000)
        stamp = datetime.datetime.fromtimestamp(now / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        room = {'schema': 1, 'records': [dict(schema=1, channel=channel, source=room_source(channel),
            value='unknown', observed_at=stamp, expires_at=now + 90000) for channel in VALUES]}
        image = np.zeros((1080, 1920, 3), np.uint8)
        def frame_with_playback(snapshot, observed_now, seconds, playback):
            self.assertEqual({row['channel'] for row in snapshot['records']}, set(VALUES))
            received.append((seconds, playback))
            return image
        room_frames = RoomFrameSource(lambda: room, lambda *args: self.fail('must not drop playback'),
            image, image, now=lambda: now, render_with_playback=frame_with_playback)
        provider = AudioClockFrameSource(room_frames, source)
        self.twin.av.AudioFrame = SimpleNamespace(from_ndarray=lambda *args, **kwargs: SimpleNamespace())
        self.twin.av.VideoFrame = SimpleNamespace(from_ndarray=lambda *args, **kwargs:
            SimpleNamespace(width=1920, height=1080, label='clock-fixture'))
        result = self.twin.encode_twin(None, None, Path('output'), time.time() + 30, None,
            seconds=.25, paced=False, width=1920, height=1080, frame_source=provider, audio_source=source)
        self.assertEqual(result['video_frames'], 5)
        self.assertEqual([row[0] for row in received], [index / 20 for index in range(5)])
        self.assertEqual([row[1]['samplePosition'] for row in received], [index * 2400 for index in range(5)])
        self.assertTrue(all(row[1]['levels'] is None for row in received))
        self.assertTrue(self.output.started and self.output.closed)
        self.assertEqual(len([call for call in self.open_calls if call[1].get('mode')=='w']),1)

    def test_stereo_writer_uses_frame_clock_not_interleaved_scalar_count(self):
        import numpy as np
        class Source:
            sample_rate = 48000
            frame_samples = 1024
            channels = 2
            position = 0
            def render(source):
                source.position += 1024
                return np.tile(np.array([1, -2], dtype=np.int16), 1024).reshape(1, 2048)
        seen = []
        def audio_frame(pcm, **options):
            self.assertEqual(pcm.shape, (1, 2048))
            self.assertEqual(options, {'format': 's16', 'layout': 'stereo'})
            seen.append(pcm.copy())
            return SimpleNamespace()
        self.twin.av.AudioFrame = SimpleNamespace(from_ndarray=audio_frame)
        result = self.encode(audio_source=Source())
        audio = [row for row in self.output.written if row[0] == 'audio']
        self.assertEqual([row[2] for row in audio], list(range(0, 12000, 1024)))
        self.assertEqual(len(seen), 12)
        self.assertEqual(result['video_frames'], 5)
        self.assertEqual(self.output.audio.layout, 'stereo')
        self.assertEqual(self.output.audio.bit_rate, 192000)

    def test_writer_refuses_unsupported_channel_counts_before_opening_output(self):
        for channels in (0, 3, True, 2.0):
            source = SimpleNamespace(sample_rate=48000, frame_samples=1024, channels=channels,
                                     position=0, render=lambda: self.fail('invalid source rendered'))
            with self.assertRaises(ValueError):
                self.encode(audio_source=source)
        self.assertEqual(self.open_calls, [])

    def test_stop_during_pcm_preparation_cannot_send_a_late_audio_frame(self):
        import numpy as np
        class Source:
            sample_rate=48000;frame_samples=1024;position=0
            def render(source):
                source.position+=1024
                self.twin.HALT.set()
                return np.zeros((1,1024),dtype=np.int16)
        self.twin.av.AudioFrame=SimpleNamespace(from_ndarray=lambda *args,**kwargs:self.fail('late audio frame'))
        result=self.encode(audio_source=Source())
        self.assertEqual(result['video_frames'],0)
        self.assertFalse(self.output.written)

    def test_loss_then_recovery_keeps_one_output_and_continuous_packet_timestamps(self):
        def snapshot(t):
            i = round(t * 20)
            if i == 1:
                raise RuntimeError('synthetic observation failure')
            return ['on', None, 'off', 'unknown', 'unavailable'][i]
        seen = []
        result = self.encode(snapshot, holding_frame=Path('holding'), unavailable_frame=Path('unavailable'),
                             on_state=lambda state, frame: seen.append((state, frame)))
        video = [x for x in self.output.written if x[0] == 'video']
        audio = [x for x in self.output.written if x[0] == 'audio']
        self.assertEqual([x[1] for x in video], ['room-on', 'unavailable', 'room-off', 'unavailable', 'unavailable'])
        self.assertEqual([x[2] for x in video], list(range(5)))
        self.assertEqual([x[2] for x in audio], list(range(5)))
        self.assertEqual(result['video_frames'], 5)
        self.assertEqual(sum(result['compositions'].values()), 5)
        self.assertEqual(seen, [('on', 0), ('unavailable', 1), ('off', 2), ('unknown', 3), ('unavailable', 4)])
        self.assertEqual(sum(x[1].get('mode') == 'w' for x in self.open_calls), 1)
        self.assertTrue(self.output.closed)

    def test_frame_selection_failure_holds_then_recovers(self):
        class Frames(dict):
            failed = False
            def __getitem__(self, key):
                if not self.failed:
                    self.failed = True
                    raise ValueError('synthetic frame-selection failure')
                return super().__getitem__(key)
        self.frames = Frames(self.frames)
        result = self.encode(holding_frame=Path('holding'), unavailable_frame=Path('unavailable'))
        video = [x[1] for x in self.output.written if x[0] == 'video']
        self.assertEqual(video, ['holding'] + ['room-on'] * 4)
        self.assertEqual(result['compositions']['holding'], 1)
        self.assertEqual(result['compositions']['on'], 4)

    def test_fallback_is_not_silently_enabled(self):
        def bad(_):
            raise RuntimeError('observation failure')
        with self.assertRaises(RuntimeError):
            self.encode(bad)
        self.assertTrue(self.output.closed)

    def test_incomplete_card_configuration_fails_before_output_open(self):
        with self.assertRaises(ValueError):
            self.encode(holding_frame=Path('holding'))
        self.assertEqual(self.open_calls, [])

    def test_explicit_1080_dimensions_reach_room_and_holding_loaders(self):
        sizes = []
        def frames(path, **dimensions):
            sizes.append(('room', dimensions))
            return self.frames
        def card(path, **dimensions):
            sizes.append((str(path), dimensions))
            return SimpleNamespace(label=str(path))
        self.twin.load_frames = frames
        self.twin.load_holding_frame = card
        self.encode(width=1920, height=1080, holding_frame=Path('holding'),
                    unavailable_frame=Path('unavailable'))
        self.assertEqual(sizes, [(name, {'width': 1920, 'height': 1080})
                                for name in ('room', 'holding', 'unavailable')])
        self.assertEqual((self.twin.WIDTH, self.twin.HEIGHT), (2560, 1440))
        self.assertEqual((self.output.video.width, self.output.video.height), (1920, 1080))

    def test_bad_encoder_dimensions_fail_before_any_output_open(self):
        for width, height in [(True, 1080), (1921, 1080), (1920, 1079),
                              (0, 1080), (2562, 1440), (1920, 1442)]:
            with self.subTest(width=width, height=height), self.assertRaises(ValueError):
                self.encode(width=width, height=height)
        self.assertEqual(self.open_calls, [])

    def test_network_mux_failure_remains_fatal_not_another_publisher(self):
        self.output.fail_mux = True
        with self.assertRaises(RuntimeError):
            self.encode(holding_frame=Path('holding'), unavailable_frame=Path('unavailable'), network=True)
        self.assertTrue(self.output.closed)
        outputs = [x for x in self.open_calls if x[1].get('mode') == 'w']
        self.assertEqual(len(outputs), 1)
        self.assertEqual(outputs[0][1]['options']['tls_verify'], '1')

    def test_lag_guard_is_not_swallowed_by_holding_mode(self):
        with patch.object(self.twin.time, 'monotonic', side_effect=[0, 0, 3, 3]):
            with self.assertRaisesRegex(RuntimeError, 'encoder cannot sustain real time'):
                self.twin.encode_twin(Path('media'), Path('assets'), Path('output'), time.time() + 30,
                    lambda _: 'on', seconds=.25, paced=True,
                    holding_frame=Path('holding'), unavailable_frame=Path('unavailable'))
        self.assertTrue(self.output.closed)

    def test_deadline_and_explicit_halt_do_not_loop_holding_frames(self):
        for halt in (False, True):
            if halt:
                self.twin.HALT.set()
            result = self.twin.encode_twin(Path('media'), Path('assets'), Path('output'),
                time.time() - 1 if not halt else time.time() + 30, lambda _: 'on', paced=False,
                holding_frame=Path('holding'), unavailable_frame=Path('unavailable'))
            self.assertEqual(result['video_frames'], 0)
            self.assertTrue(self.output.closed)

    def test_whole_room_feed_uses_the_same_writer_and_original_audio_schedule(self):
        import datetime
        import numpy as np
        from room_frame_source import RoomFrameSource
        from room_state import source
        now = 1796900000000
        record = {'schema': 1, 'channel': 'lights.tall', 'source': source('lights.tall'),
                  'value': 'on', 'expires_at': now + 90000,
                  'observed_at': datetime.datetime.fromtimestamp(now / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')}
        observations = iter([{'schema': 1, 'records': []} if i == 1 else
                             {'schema': 1, 'records': [record]} for i in range(5)])
        room = np.ones((2, 2, 3), np.uint8)
        def render(snapshot, observed_now, elapsed):
            if round(elapsed * 20) == 2:
                raise RuntimeError('synthetic unavailable asset context')
            return room
        provider = RoomFrameSource(lambda: next(observations), render,
            np.full_like(room, 2), np.full_like(room, 3), width=2, height=2, now=lambda: now)
        self.twin.WIDTH = self.twin.HEIGHT = 2
        def convert(image, format):
            return SimpleNamespace(width=2, height=2,
                                   label={1:'room', 2:'holding', 3:'unavailable'}[int(image[0, 0, 0])])
        self.twin.av.VideoFrame = SimpleNamespace(from_ndarray=convert)
        def no_legacy_assets(_): raise AssertionError('legacy assets loaded for full-room source')
        self.twin.load_frames = no_legacy_assets
        result = self.twin.encode_twin(Path('media'), None, Path('output'), time.time()+30,
            None, seconds=.25, paced=False, frame_source=provider)
        self.assertEqual(self.output.video.options['preset'], 'ultrafast')
        self.assertEqual(self.output.video.codec_context.thread_count, 1)
        video = [row for row in self.output.written if row[0] == 'video']
        audio = [row for row in self.output.written if row[0] == 'audio']
        self.assertEqual([row[1] for row in video], ['room', 'unavailable', 'holding', 'room', 'room'])
        self.assertEqual([row[2] for row in video], list(range(5)))
        self.assertEqual([row[2] for row in audio], list(range(5)))
        self.assertEqual(result['compositions']['room'], 3)
        self.assertEqual(len([c for c in self.open_calls if c[1].get('mode') == 'w']), 1)

    def test_whole_room_source_cannot_silently_mix_with_legacy_inputs(self):
        with self.assertRaises(ValueError):
            self.encode(frame_source=SimpleNamespace(frame=lambda _: None))
        self.assertEqual(self.open_calls, [])

    def test_updating_room_is_encoded_and_counted_separately_from_current(self):
        import numpy as np
        self.twin.WIDTH = self.twin.HEIGHT = 2
        self.twin.av.VideoFrame = SimpleNamespace(from_ndarray=lambda *_a, **_kw:
            SimpleNamespace(width=2,height=2,label='updating'))
        result=self.twin.encode_twin(Path('media'),None,Path('output'),time.time()+30,
            None,seconds=.25,paced=False,frame_source=SimpleNamespace(
                frame=lambda _: (np.ones((2,2,3),np.uint8),'room-updating')))
        self.assertEqual(result['video_frames'],5)
        self.assertEqual(result['compositions']['room-updating'],5)
        self.assertEqual(result['compositions']['room'],0)
        self.assertEqual(result['compositions']['holding'],0)

    def test_arbitrary_whole_room_status_is_still_refused(self):
        import numpy as np
        with self.assertRaisesRegex(ValueError,'invalid whole-room frame status'):
            self.twin.encode_twin(Path('media'),None,Path('output'),time.time()+30,
                None,seconds=.25,paced=False,frame_source=SimpleNamespace(
                    frame=lambda _: (np.ones((2,2,3),np.uint8),'pretend-current')))
        self.assertTrue(self.output.closed)

    def test_context_update_is_encoded_without_being_counted_as_current(self):
        import numpy as np
        self.twin.WIDTH=self.twin.HEIGHT=2
        self.twin.av.VideoFrame=SimpleNamespace(from_ndarray=lambda *_a,**_kw:
            SimpleNamespace(width=2,height=2,label='context-updating'))
        result=self.twin.encode_twin(Path('media'),None,Path('output'),time.time()+30,
            None,seconds=.25,paced=False,frame_source=SimpleNamespace(
                frame=lambda _:(np.ones((2,2,3),np.uint8),'room-context-updating')))
        self.assertEqual(result['video_frames'],5)
        self.assertEqual(result['compositions']['room-context-updating'],5)
        self.assertEqual(result['compositions']['room'],0)
        self.assertEqual(result['compositions']['holding'],0)

    def test_deadline_is_rechecked_after_whole_room_preparation(self):
        import numpy as np
        self.twin.WIDTH = self.twin.HEIGHT = 2
        self.twin.av.VideoFrame = SimpleNamespace(from_ndarray=lambda *_a, **_kw:
                                                 SimpleNamespace(width=2, height=2, label='too-late'))
        wall = [0]
        def late(elapsed):
            wall[0] = 100
            return np.zeros((2, 2, 3), np.uint8), 'room'
        with patch.object(self.twin.time, 'time', side_effect=lambda: wall[0]):
            result = self.twin.encode_twin(Path('media'), None, Path('output'), 100,
                None, seconds=.25, paced=False, frame_source=SimpleNamespace(frame=late))
        self.assertEqual(result['video_frames'], 0)
        self.assertFalse(any(row[0] == 'video' for row in self.output.written))
        self.assertTrue(self.output.closed)

    def test_slow_whole_room_preparation_cannot_bypass_lag_guard(self):
        import numpy as np
        self.twin.WIDTH = self.twin.HEIGHT = 2
        self.twin.av.VideoFrame = SimpleNamespace(from_ndarray=lambda *_a, **_kw:
                                                 SimpleNamespace(width=2, height=2, label='too-late'))
        clock = [0]
        def late(elapsed):
            clock[0] = 3
            return np.zeros((2, 2, 3), np.uint8), 'room'
        with patch.object(self.twin.time, 'monotonic', side_effect=lambda: clock[0]):
            with self.assertRaisesRegex(RuntimeError, 'encoder cannot sustain real time'):
                self.twin.encode_twin(Path('media'), None, Path('output'), time.time()+30,
                    None, seconds=.25, paced=True, frame_source=SimpleNamespace(frame=late))
        self.assertFalse(any(row[0] == 'video' for row in self.output.written))
        self.assertTrue(self.output.closed)


if __name__ == '__main__':
    unittest.main()
