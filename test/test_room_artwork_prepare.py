# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Event-controlled artwork ownership and latest-only worker tests."""
import copy
import hashlib
from pathlib import Path
import sys
import threading
import tempfile
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts/guest'))
from room_artwork_prepare import ArtworkPreparer
from room_player_artwork import PreparedPlayerArtwork, player_artwork_key
from room_seasonal_audio import SeasonalAudioSource, RATE, FRAME_SAMPLES
from room_playlist_audio import PlaylistAudioSource


PLAYBACK = dict(status='playing', playing=True, levels=None,
    tracks=[dict(id='diagnostic', title='Original diagnostic artwork', durationSeconds=3)],
    index=0, elapsedSeconds=0, transitionTitle=None)


def texture(value=7):
    return np.frombuffer(bytes([value]) * (360*640*3), np.uint8).reshape(360, 640, 3)


class ArtworkPreparationTests(unittest.TestCase):
    def test_initial_crossfade_and_end_caption_use_only_exact_prepared_images(self):
        calls=[]
        def read(playback,**kwargs):
            calls.append(threading.get_ident())
            return texture(int(playback['elapsedSeconds'])+7)
        worker=self.worker(read,prefetch=True)
        actual={**copy.deepcopy(PLAYBACK),'samplePosition':0,'sampleRate':48000}
        actual['mix']=[dict(tracks=copy.deepcopy(actual['tracks']),index=0,elapsedSeconds=0,gain=gain)
                       for gain in (1,0)]
        original=copy.deepcopy(actual)
        worker.request(actual)
        initial=worker.wait_current(2)
        self.assertIsNotNone(worker.wait_prefetched(2))
        self.assertIs(worker.selection(),initial)
        self.assertLessEqual(len(worker._future_images),5)
        with worker._condition:
            # Freeze only the reader thread, not request()/selection(). All
            # three actual caption changes must already be in memory.
            with patch.object(worker.artwork,'texture',side_effect=AssertionError('writer IO')):
                for second,caption,sample in ((.05,PLAYBACK['tracks'][0]['title'],2400),
                                             (1,PLAYBACK['tracks'][0]['title'],48000),
                                             (1.05,None,50400)):
                    produced={**actual,'elapsedSeconds':second,'transitionTitle':caption,
                              'samplePosition':sample}
                    worker.request(produced)
                    selected=worker.selection()
                    self.assertIsNotNone(selected)
                    self.assertEqual(selected.key[0],player_artwork_key(produced))
                    self.assertEqual(produced['samplePosition'],sample)
        self.assertEqual(actual,original)
        self.assertTrue(all(thread!=threading.get_ident() for thread in calls))

    def test_two_source_lookahead_is_bounded_and_contains_no_audio_clock(self):
        actual=copy.deepcopy(PLAYBACK)
        actual.update(samplePosition=0,sampleRate=48000)
        other=[dict(id='second',title='Second source',durationSeconds=3)]
        actual['mix']=[dict(tracks=actual['tracks'],index=0,elapsedSeconds=0),
                       dict(tracks=other,index=0,elapsedSeconds=0)]
        lookups=ArtworkPreparer._lookups(actual)
        self.assertEqual(len(lookups),7)
        self.assertEqual(len({player_artwork_key(row) for row in lookups}),7)
        self.assertTrue(all('samplePosition' not in row and 'sampleRate' not in row for row in lookups))
        self.assertEqual({row['tracks'][0]['id'] for row in lookups},{'diagnostic','second'})
        for row in lookups:
            other_title='Second source' if row['tracks']==actual['tracks'] else actual['tracks'][0]['title']
            self.assertIn(row['transitionTitle'],(None,other_title))

    def test_distinct_produced_sources_cross_midpoint_and_end_without_writer_io(self):
        source=SeasonalAudioSource(np.full(3*RATE,1000,dtype=np.int16),
            np.full(4*RATE,3000,dtype=np.int16),lambda:None)
        worker=self.worker(lambda *args,**kwargs:texture(),prefetch=True)
        with patch('room_seasonal_audio.christmas_enabled',return_value=True):
            source.render()
            initial=source.playback(0)
            self.assertNotEqual(initial['mix'][0]['tracks'],initial['mix'][1]['tracks'])
            worker.request(initial)
            self.assertIsNotNone(worker.wait_current(2))
            self.assertIsNotNone(worker.wait_prefetched(2))
            seen=[]
            with worker._condition:
                with patch.object(worker.artwork,'texture',side_effect=AssertionError('writer IO')):
                    while source.position<=RATE+FRAME_SAMPLES:
                        position=source.position
                        source.render()
                        actual=source.playback(position)
                        worker.request(actual)
                        selected=worker.selection()
                        self.assertIsNotNone(selected,(position,actual))
                        self.assertEqual(selected.key[0],player_artwork_key(actual))
                        self.assertEqual(actual['samplePosition'],position)
                        seen.append((actual['tracks'][0]['id'],actual['transitionTitle']))
            self.assertIn(('everyday','Christmas PCM loop'),seen)
            self.assertIn(('christmas','Everyday PCM loop'),seen)
            self.assertIn(('christmas',None),seen)

    def test_both_sources_prepare_wrapped_tracks_and_transition_titles(self):
        actual=copy.deepcopy(PLAYBACK)
        other=[dict(id='second',title='Second source',durationSeconds=3),
               dict(id='third',title='Third source',durationSeconds=4)]
        actual['mix']=[dict(tracks=actual['tracks'],index=0,elapsedSeconds=2.9),
                       dict(tracks=other,index=0,elapsedSeconds=2.9)]
        actual['elapsedSeconds']=2.9
        keys={player_artwork_key(row) for row in ArtworkPreparer._lookups(actual)}
        for tracks,index,captions in ((actual['tracks'],0,(None,'Second source','Third source')),
                                     (other,1,(None,actual['tracks'][0]['title']))):
            for caption in captions:
                produced={**actual,'tracks':tracks,'index':index,'elapsedSeconds':0,
                          'transitionTitle':caption}
                self.assertIn(player_artwork_key(produced),keys)

    def worker(self, read, **options):
        worker = ArtworkPreparer(SimpleNamespace(texture=read),**options).start()
        self.addCleanup(worker.close)
        return worker

    def test_prefetch_reuses_retained_exact_key_textures(self):
        calls=[]
        def read(playback,**kwargs):
            calls.append(player_artwork_key(playback))
            return texture()
        actual=copy.deepcopy(PLAYBACK)
        other=[dict(id='second',title='Second source',durationSeconds=3)]
        actual['mix']=[dict(tracks=actual['tracks'],index=0,elapsedSeconds=0),
                       dict(tracks=other,index=0,elapsedSeconds=0)]
        worker=self.worker(read,prefetch=True)
        worker.request(actual)
        self.assertIsNotNone(worker.wait_current(2))
        self.assertIsNotNone(worker.wait_prefetched(2))
        retained={image.key[0]:image.texture for image in worker._future_images}
        counts={key:calls.count(key) for key in retained}
        actual['transitionTitle']='Second source'
        worker.request(actual)
        self.assertIsNotNone(worker.selection())
        self.assertIsNotNone(worker.wait_prefetched(2))
        for key,image in retained.items():
            self.assertEqual(calls.count(key),counts[key],'Retained key was decoded again')
            selected=next(row for row in (*worker._future_images,worker.selection()) if row.key[0]==key)
            self.assertIs(selected.texture,image)

    def test_mix_only_track_changes_refresh_without_invalidating_current_image(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        path=Path(temporary.name)/'other-playlist.wav'
        with wave.open(str(path),'wb') as out:
            out.setparams((1,2,RATE,0,'NONE','not compressed'))
            out.writeframes(np.full(3*RATE,3000,dtype='<i2').tobytes())
        manifest=dict(schema=1,sampleRate=RATE,channels=1,frames=3*RATE,
            wavSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            tracks=[dict(id=str(index),title=f'Other track {index}',startFrame=index*RATE,frames=RATE)
                    for index in range(3)])
        playlist=PlaylistAudioSource(path,manifest);self.addCleanup(playlist.close)
        source=SeasonalAudioSource(np.full(RATE,1000,dtype=np.int16),playlist,lambda:None)
        worker=self.worker(lambda *args,**kwargs:texture(),prefetch=True)
        with patch('room_seasonal_audio.christmas_enabled',return_value=False):
            source.render();initial=source.playback(0)
            version=worker.request(initial)
            selected=worker.wait_current(2)
            self.assertIsNotNone(worker.wait_prefetched(2))
            while source.position<int(2.1*RATE):
                position=source.position;source.render();actual=source.playback(position)
                self.assertEqual(worker.request(actual),version)
                self.assertIs(worker.selection(),selected)
                self.assertIsNotNone(worker.wait_prefetched(2))
        self.assertEqual(actual['mix'][1]['index'],2)
        with patch('room_seasonal_audio.christmas_enabled',return_value=True):
            source.render();position=source.position;source.render()
            produced=source.playback(position)
        self.assertEqual(produced['transitionTitle'],'Other track 2')
        with worker._condition:
            with patch.object(worker.artwork,'texture',side_effect=AssertionError('writer IO')):
                worker.request(produced)
                self.assertIsNotNone(worker.selection())
                self.assertEqual(worker.selection().key[0],player_artwork_key(produced))

    def test_mix_signature_ignores_gain_subsecond_progress_and_pcm_clock(self):
        actual=copy.deepcopy(PLAYBACK)
        actual['mix']=[dict(tracks=actual['tracks'],index=0,elapsedSeconds=.1,gain=gain)
                       for gain in (1,0)]
        changed=copy.deepcopy(actual)
        changed.update(samplePosition=20000,sampleRate=RATE)
        for row in changed['mix']:row.update(gain=.5,elapsedSeconds=.4,samplePosition=20000)
        self.assertEqual(ArtworkPreparer._mix_key(actual),ArtworkPreparer._mix_key(changed))
        changed['mix'][1]['elapsedSeconds']=1
        self.assertNotEqual(ArtworkPreparer._mix_key(actual),ArtworkPreparer._mix_key(changed))

    def test_superseded_prefetch_stops_after_the_inflight_read(self):
        entered,release=threading.Event(),threading.Event()
        calls=[]
        def read(playback,**kwargs):
            calls.append(player_artwork_key(playback))
            if len(calls)==2:
                entered.set()
                if not release.wait(2):raise RuntimeError('missing test release')
            return texture()
        worker=self.worker(read,prefetch=True)
        self.addCleanup(release.set)
        actual=copy.deepcopy(PLAYBACK)
        actual['mix']=[dict(tracks=actual['tracks'],index=0,elapsedSeconds=0),
                       dict(tracks=[dict(id='second',title='Second source',durationSeconds=3)],
                            index=0,elapsedSeconds=0)]
        worker.request(actual)
        self.assertIsNotNone(worker.wait_current(2))
        self.assertTrue(entered.wait(2))
        changed={**PLAYBACK,'tracks':[dict(id='new',title='New actual track',durationSeconds=3)]}
        worker.request(changed)
        release.set()
        selected=worker.wait_current(2)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.key[0],player_artwork_key(changed))
        self.assertIsNotNone(worker.wait_prefetched(2))
        self.assertEqual(calls[2],player_artwork_key(changed))
        new_keys={player_artwork_key(changed),player_artwork_key(ArtworkPreparer._next_lookup(changed))}
        self.assertTrue(all(key in new_keys for key in calls[2:]))
        self.assertTrue(all(image.key[0] in new_keys for image in worker._future_images))

    def test_close_cancels_the_remaining_prefetch_fanout(self):
        entered,release=threading.Event(),threading.Event()
        calls=[]
        def read(playback,**kwargs):
            calls.append(player_artwork_key(playback))
            if len(calls)==2:
                entered.set()
                if not release.wait(2):raise RuntimeError('missing test release')
            return texture()
        worker=self.worker(read,prefetch=True)
        self.addCleanup(release.set)
        actual=copy.deepcopy(PLAYBACK)
        actual['mix']=[dict(tracks=actual['tracks'],index=0,elapsedSeconds=0),
                       dict(tracks=[dict(id='second',title='Second source',durationSeconds=3)],
                            index=0,elapsedSeconds=0)]
        worker.request(actual)
        self.assertIsNotNone(worker.wait_current(2))
        self.assertTrue(entered.wait(2))
        # A provider call already in progress cannot be interrupted. Mark
        # shutdown now, release that one call, then join normally.
        with self.assertRaises(RuntimeError):worker.close(timeout=0)
        release.set()
        worker.close(timeout=2)
        self.assertEqual(len(calls),2)
        self.assertIsNone(worker.selection())

    def test_failed_thread_launch_can_be_closed_without_joining_unstarted_thread(self):
        worker = ArtworkPreparer(SimpleNamespace(texture=lambda *args, **kwargs: texture()))
        with patch('threading.Thread.start', side_effect=RuntimeError('cannot start thread')):
            with self.assertRaises(RuntimeError): worker.start()
        self.assertIsNone(worker._thread)
        worker.close()

    def test_reads_off_writer_and_reuses_integer_second_and_colour(self):
        calls = []
        def read(playback, **kwargs):
            calls.append((threading.get_ident(), kwargs))
            return texture()
        worker = self.worker(read)
        version = worker.request(PLAYBACK, cheerlights_color='#AAbbCC')
        prepared = worker.wait_current(2)
        self.assertIsNotNone(prepared)
        self.assertEqual(worker.request({**PLAYBACK, 'elapsedSeconds': .9}, cheerlights_color='#aabbcc'), version)
        self.assertIs(worker.selection(), prepared)
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0][0], threading.get_ident())
        self.assertEqual(calls[0][1]['cheerlights_color'], '#aabbcc')
        self.assertGreater(worker.request(PLAYBACK, cheerlights_color='#ffffff'), version)
        self.assertIsNotNone(worker.wait_current(2))
        self.assertEqual(len(calls), 2)

    def test_prefetch_is_selected_only_by_exact_actual_request_without_writer_io(self):
        calls=[]
        def read(playback,**kwargs):
            calls.append((threading.get_ident(),copy.deepcopy(playback)))
            return texture(int(playback['elapsedSeconds']))
        worker=self.worker(read,prefetch=True)
        actual={**PLAYBACK,'samplePosition':0,'sampleRate':48000}
        original=copy.deepcopy(actual)
        first=worker.request(actual)
        ready=worker.wait_current(2)
        cached=worker.wait_prefetched(2)
        self.assertIsNotNone(cached)
        self.assertEqual(cached.texture[0,0,0],1)
        self.assertIs(worker.selection(),ready,'Future metadata must not become current')
        self.assertEqual(actual,original)
        self.assertNotIn('samplePosition',calls[1][1])
        self.assertNotIn('sampleRate',calls[1][1])
        self.assertTrue(all(thread!=threading.get_ident() for thread,_ in calls))
        next_actual={**actual,'samplePosition':48000,'elapsedSeconds':1}
        # A concurrent future lookup may run, but request()/selection() must
        # neither read the provider nor advance any audio position.
        worker.artwork.texture=lambda *args,**kwargs: texture(9)
        version=worker.request(next_actual)
        self.assertGreater(version,first)
        self.assertEqual(worker.selection().version,version)
        self.assertIs(worker.selection().texture,cached.texture)
        self.assertEqual(next_actual['samplePosition'],48000)

    def test_exact_prefetched_text_can_change_only_its_neutral_colour_slot(self):
        provider=object.__new__(PreparedPlayerArtwork)
        provider.texture=lambda playback,**kwargs:texture(int(playback['elapsedSeconds'])+7)
        worker=ArtworkPreparer(provider,prefetch=True).start();self.addCleanup(worker.close)
        worker.request(PLAYBACK,cheerlights_color='#112233')
        self.assertIsNotNone(worker.wait_current(2))
        cached=worker.wait_prefetched(2);self.assertIsNotNone(cached)
        current=worker.selection()
        worker.request({**PLAYBACK,'elapsedSeconds':.5},cheerlights_color='#112233')
        self.assertIs(worker.selection(),current)
        self.assertIs(worker._prefetched,cached,'Same-key acknowledgements must not erase the next image')
        actual={**PLAYBACK,'elapsedSeconds':1,'samplePosition':48000,'sampleRate':48000}
        with patch.object(provider,'texture',side_effect=AssertionError('writer file IO')):
            worker.request(actual,cheerlights_color='#ffffff')
            selected=worker.selection();self.assertIsNotNone(selected)
            image=selected.texture
            np.testing.assert_array_equal(image[22:28,600:610],255)
            restored=image.copy();restored[22:28,600:610]=cached.texture[22:28,600:610]
            np.testing.assert_array_equal(restored,cached.texture)
            self.assertFalse(image.flags.writeable)

    def test_prefetch_miss_keeps_current_but_actual_missing_key_fails(self):
        worker=self.worker(lambda playback,**kwargs:texture() if playback['elapsedSeconds']==0 else None,
                           prefetch=True)
        worker.request(PLAYBACK)
        ready=worker.wait_current(2)
        self.assertIsNone(worker.wait_prefetched(2))
        self.assertIs(worker.selection(),ready)
        self.assertIsNone(worker.failure)
        worker.request({**PLAYBACK,'elapsedSeconds':1})
        self.assertIsNone(worker.wait_current(2))
        self.assertEqual(worker.failure,'artwork-preparation-failed')

    def test_prefetched_colour_or_title_cannot_satisfy_another_actual_key(self):
        entered,release=threading.Event(),threading.Event()
        def read(playback,**kwargs):
            if kwargs['cheerlights_color']=='#ffffff':
                entered.set()
                if not release.wait(2):raise RuntimeError('missing test release')
            return texture()
        worker=self.worker(read,prefetch=True)
        worker.request(PLAYBACK,cheerlights_color='#112233')
        self.assertIsNotNone(worker.wait_current(2));self.assertIsNotNone(worker.wait_prefetched(2))
        changed={**PLAYBACK,'elapsedSeconds':1,
                 'tracks':[{**PLAYBACK['tracks'][0],'title':'Different actual title'}]}
        try:
            worker.request(changed,cheerlights_color='#ffffff')
            self.assertTrue(entered.wait(2))
            self.assertIsNone(worker.selection())
            with self.assertRaises(ValueError):worker.request(None)
            self.assertIsNone(worker._prefetched)
        finally:release.set()

    def test_next_lookup_wraps_track_without_making_an_audio_position(self):
        playback={**PLAYBACK,'elapsedSeconds':2.9,'samplePosition':139200,'sampleRate':48000,
                  'tracks':PLAYBACK['tracks']+[dict(id='second',title='Another original track',durationSeconds=2)]}
        lookup=ArtworkPreparer._next_lookup(playback)
        self.assertEqual((lookup['index'],lookup['elapsedSeconds']),(1,0))
        self.assertNotIn('samplePosition',lookup)
        self.assertIsNone(ArtworkPreparer._next_lookup({**PLAYBACK,
            'tracks':[{**PLAYBACK['tracks'][0],'durationSeconds':1}]}))

    def test_latest_pending_only_and_metadata_detached(self):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        calls = []
        def read(playback, **kwargs):
            calls.append(playback['elapsedSeconds'])
            if len(calls) == 1:
                entered.set()
                if not release.wait(2): raise RuntimeError('missing test release')
            return texture(int(playback['elapsedSeconds']))
        worker = self.worker(read)
        try:
            worker.request(PLAYBACK)
            self.assertTrue(entered.wait(2))
            worker.request({**PLAYBACK, 'elapsedSeconds': 1})
            latest = copy.deepcopy({**PLAYBACK, 'elapsedSeconds': 2})
            version = worker.request(latest)
            latest['tracks'].clear()
            self.assertIsNone(worker.selection())
            release.set()
            prepared = worker.wait_current(2)
            self.assertIsNotNone(prepared)
            self.assertEqual(prepared.version, version)
            self.assertEqual(calls, [0, 2])
            self.assertEqual(prepared.texture[0, 0, 0], 2)
        finally:
            release.set()

    def test_invalid_metadata_or_colour_cancels_ready_selection_and_recovers(self):
        worker = self.worker(lambda *args, **kwargs: texture())
        for invalid, colour in ((None, None), ({}, None), (PLAYBACK, 'red')):
            worker.request(PLAYBACK)
            self.assertIsNotNone(worker.wait_current(2))
            with self.assertRaises(ValueError):
                worker.request(invalid, cheerlights_color=colour)
            self.assertIsNone(worker.selection())
        worker.request(PLAYBACK)
        self.assertIsNotNone(worker.wait_current(2))

    def test_failure_is_sanitised_and_unchanged_request_not_retried(self):
        calls = []
        def read(*args, **kwargs):
            calls.append(1)
            raise RuntimeError('secret/private/path')
        worker = self.worker(read)
        version = worker.request(PLAYBACK)
        self.assertIsNone(worker.wait_current(2))
        self.assertEqual(worker.failure, 'artwork-preparation-failed')
        self.assertEqual(worker.request(PLAYBACK), version)
        self.assertIsNone(worker.wait_current(0))
        self.assertEqual(calls, [1])
        worker.request({**PLAYBACK, 'elapsedSeconds': 1})
        self.assertIsNone(worker.wait_current(2))
        self.assertEqual(calls, [1, 1])

    def test_output_is_detached_immutable_and_old_selection_survives(self):
        owner = np.full((360, 640, 3), 9, np.uint8)
        view = owner.view()
        view.setflags(write=False)
        worker = self.worker(lambda *args, **kwargs: view)
        worker.request(PLAYBACK)
        prepared = worker.wait_current(2)
        self.assertIsNotNone(prepared)
        owner[:] = 0
        self.assertEqual(prepared.texture[0, 0, 0], 9)
        with self.assertRaises(ValueError): prepared.texture.setflags(write=True)
        worker.request({**PLAYBACK, 'elapsedSeconds': 1})
        self.assertIsNotNone(worker.wait_current(2))
        self.assertEqual(prepared.texture[0, 0, 0], 9)

    def test_missing_writable_or_wrong_shape_texture_is_rejected(self):
        for result in (None, np.zeros((360, 640, 3), np.uint8), texture()[:1]):
            with self.subTest(shape=getattr(result, 'shape', None)):
                worker = self.worker(lambda *args, **kwargs: result)
                worker.request(PLAYBACK)
                self.assertIsNone(worker.wait_current(2))
                self.assertEqual(worker.failure, 'artwork-preparation-failed')

    def test_shutdown_timeout_keeps_provider_owned_and_prevents_publication(self):
        entered, release = threading.Event(), threading.Event()
        def read(*args, **kwargs):
            entered.set()
            if not release.wait(2): raise RuntimeError('missing test release')
            return texture()
        worker = self.worker(read)
        try:
            worker.request(PLAYBACK)
            self.assertTrue(entered.wait(2))
            with self.assertRaisesRegex(RuntimeError, 'still owns provider'):
                worker.close(timeout=0)
            self.assertIsNone(worker.selection())
            with self.assertRaises(RuntimeError): worker.request(PLAYBACK)
        finally:
            release.set()
            worker.close()
        self.assertIsNone(worker.selection())


if __name__ == '__main__': unittest.main()
