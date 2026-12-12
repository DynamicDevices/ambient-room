# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""CLI admission guards only; real encoder proof is separate."""
import importlib.util
import contextlib
import datetime
import io
import json
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch
import numpy as np

GUEST=Path(__file__).parents[1]/'scripts/guest'
sys.path.insert(0,str(GUEST))
from room_state import VALUES, source


class NativeEntrypointTests(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location('native_cli_guard_test',GUEST/'stream-twin.py')
        self.module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'av':SimpleNamespace()}):spec.loader.exec_module(self.module)
        self.common=['stream-twin.py','--media','media','--room-config','fixture.json',
            '--native-executable','/explicit/ambient-room-compositor','--width','1920',
            '--height','1080','--holding-frame','holding.png','--unavailable-frame','unavailable.png',
            '--test-output','new.flv']

    def test_native_entrypoint_never_selects_live_mqtt_or_unpaced_operation(self):
        cases=[self.common+['--mqtt-config','private.json'],self.common+['--unpaced']]
        for flag in ('--test-output','--native-executable','--holding-frame','--unavailable-frame'):
            args=self.common.copy();index=args.index(flag);del args[index:index+2];cases.append(args)
        for flag,value in (('--native-executable','relative'),('--width','2560'),('--height','1440')):
            args=self.common.copy();args[args.index(flag)+1]=value;cases.append(args)
        for args in cases:
            with self.subTest(arguments=args),patch.object(sys,'argv',args):
                with self.assertRaises(ValueError):self.module.main()

    def test_legacy_path_cannot_silently_ignore_native_executable(self):
        with patch.object(sys,'argv',['stream-twin.py','--media','media','--assets','assets',
                '--native-executable','/explicit/native','--test-output','new.flv']):
            with self.assertRaises(ValueError):self.module.main()

    def test_motion_only_import_does_not_require_optional_artwork_decoder(self):
        code="import sys; sys.path.insert(0,sys.argv[1]); sys.modules['PIL']=None; import room_native_config"
        result=subprocess.run([sys.executable,'-c',code,str(GUEST)],capture_output=True,timeout=5)
        self.assertEqual(result.returncode,0,result.stderr.decode())

    def test_native_cli_reaches_existing_session_and_writer_with_rgb_holding(self):
        now=round(time.time()*1000)
        stamp=datetime.datetime.fromtimestamp(now/1000,datetime.timezone.utc).isoformat(
            timespec='milliseconds').replace('+00:00','Z')
        initial={'schema':1,'records':[dict(schema=1,channel=channel,source=source(channel),
            value='unknown',observed_at=stamp,expires_at=now+90000) for channel in VALUES]}
        image=np.zeros((1080,1920,3),np.uint8)
        class Runtime:
            closed=False
            player=None
            def __enter__(self):return self
            def __exit__(self,*_):self.closed=True
            def __call__(self,*_):return image
            def prime(self,*_,**__):return image
        runtime=Runtime();calls=[]
        def encode(*args,**options):
            self.assertIsNone(args[1]);self.assertFalse(options['network'])
            self.assertTrue(options['paced']);self.assertIsNone(options['audio_source'])
            frame,state=options['frame_source'].frame(0.)
            self.assertEqual(state,'room');self.assertEqual(frame.tobytes(),image.tobytes())
            calls.append(True)
            return {'video_frames':80}
        self.module.av=SimpleNamespace(logging=SimpleNamespace(set_level=lambda _:None))
        with patch.object(sys,'argv',self.common+['--test-seconds','4']), \
             patch.dict(sys.modules,{self.module.__name__:self.module}), \
             patch('room_native_config.load_offline_runtime',return_value=(runtime,initial)), \
             patch.object(self.module,'load_holding_frame',return_value=SimpleNamespace(to_ndarray=lambda **_:image)), \
             patch.object(self.module,'encode_twin',side_effect=encode), \
             patch.object(self.module.signal,'signal'),contextlib.redirect_stdout(io.StringIO()):
            self.module.main()
        self.assertEqual(calls,[True]);self.assertTrue(runtime.closed)

    def test_native_entrypoint_requires_both_playlists_and_never_uses_them_on_legacy_path(self):
        cases=[self.common+['--everyday-playlist','everyday'],
               self.common+['--christmas-playlist','christmas'],
               ['stream-twin.py','--media','media','--assets','assets','--test-output','new.flv',
                '--everyday-playlist','everyday','--christmas-playlist','christmas']]
        for args in cases:
            with self.subTest(arguments=args),patch.object(sys,'argv',args):
                with self.assertRaises(ValueError):self.module.main()

    def test_prepared_player_is_never_silently_rendered_without_an_audio_clock(self):
        class Runtime:
            player=object();closed=False
            def __enter__(self):return self
            def __exit__(self,*_):self.closed=True
        runtime=Runtime()
        self.module.av=SimpleNamespace(logging=SimpleNamespace(set_level=lambda _:None))
        with patch.object(sys,'argv',self.common),patch.object(self.module.signal,'signal'), \
             patch('room_native_config.load_offline_runtime',return_value=(runtime,{})), \
             patch.object(self.module,'encode_twin') as writer:
            with self.assertRaisesRegex(ValueError,'produced seasonal'):
                self.module.main()
            writer.assert_not_called()
        self.assertTrue(runtime.closed)

    def test_native_cli_passes_produced_pcm_playback_and_closes_both_playlist_sources(self):
        import test_room_playlist_audio as fixtures
        directories=[]
        for _ in range(2):
            fixture=fixtures.PlaylistTests(methodName='runTest');fixture.setUp()
            self.addCleanup(fixture.tearDown)
            (fixture.path.parent/'playlist.json').write_text(json.dumps(fixture.manifest))
            directories.append(str(fixture.path.parent))
        now=round(time.time()*1000)
        stamp=datetime.datetime.fromtimestamp(now/1000,datetime.timezone.utc).isoformat(
            timespec='milliseconds').replace('+00:00','Z')
        initial={'schema':1,'records':[dict(schema=1,channel=channel,source=source(channel),
            value='unknown',observed_at=stamp,expires_at=now+90000) for channel in VALUES]}
        image=np.zeros((1080,1920,3),np.uint8)
        for fail in (False,True):
            sources=[];samples=[]
            class Runtime:
                player=object();closed=False
                def __enter__(self):return self
                def __exit__(self,*_):self.closed=True
                def __call__(self,*_):return image
                def prime(self,*_,**__):return image
                def render_with_playback(self,room,observed,elapsed,playback):
                    samples.append(playback['samplePosition'])
                    self_test.assertEqual(playback['sampleRate'],48000)
                    self_test.assertEqual(playback['tracks'][0]['id'],'a')
                    return image
            self_test=self;runtime=Runtime()
            def encode(*args,**options):
                audio=options['audio_source'];sources.extend((audio._everyday,audio._christmas))
                self.assertFalse(options['network']);self.assertTrue(options['paced'])
                pcm=audio.render()[0]
                self.assertEqual(pcm.shape,(1024,));self.assertTrue(np.any(pcm!=0))
                _,state=options['frame_source'].frame(0.)
                self.assertEqual(state,'room')
                if fail:raise RuntimeError('synthetic writer failure')
                return {'video_frames':80}
            args=self.common+['--test-seconds','4','--everyday-playlist',directories[0],
                              '--christmas-playlist',directories[1]]
            self.module.av=SimpleNamespace(logging=SimpleNamespace(set_level=lambda _:None))
            with self.subTest(fail=fail),patch.object(sys,'argv',args), \
                 patch.dict(sys.modules,{self.module.__name__:self.module}), \
                 patch('room_native_config.load_offline_runtime',return_value=(runtime,initial)), \
                 patch.object(self.module,'load_holding_frame',return_value=SimpleNamespace(to_ndarray=lambda **_:image)), \
                 patch.object(self.module,'encode_twin',side_effect=encode), \
                 patch.object(self.module.signal,'signal'),contextlib.redirect_stdout(io.StringIO()):
                if fail:
                    with self.assertRaisesRegex(RuntimeError,'synthetic writer'):self.module.main()
                else:self.module.main()
            self.assertEqual(samples,[0]);self.assertEqual(len(sources),2)
            self.assertTrue(all(source.closed for source in sources));self.assertTrue(runtime.closed)


if __name__=='__main__':unittest.main()
