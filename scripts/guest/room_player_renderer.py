# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Explicit diagnostic whole-frame handoff for a source-bound player screen.

No production admission or context loading. Each supplied monitor is
valid only at its exact captured room/phase context. Caller owns the validated
full renderer; RoomFrameSource retains observation/expiry/holding decisions.
"""
import copy
import hashlib
import json
import math
import time
import numpy as np
from room_compositor import render_plan
from room_native_compositor import DisplayTransform
from room_monitor_screen import MonitorScreenRenderer
from room_player_artwork import PreparedPlayerArtwork, player_artwork_key
from room_state import VALUES
from room_monitor_light import MonitorLightRegion
from room_monitor_prepare import MonitorLightingPreparer
from room_motion_renderer import MotionFrameRenderer
from room_artwork_prepare import ArtworkPreparer

_NO_PLAYBACK = object()


def monitor_context_digest(values, elapsed):
    if (type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0
            or not math.isfinite(elapsed * 20)):
        raise ValueError('finite exact monitor phase required')
    phase = round(elapsed * 20)
    if elapsed != phase / 20 or type(values) is not list:
        raise ValueError('exact 20Hz context required')
    rows = []
    for row in values:
        if type(row) is not dict or row.get('channel') not in VALUES:
            raise ValueError('typed room context required')
        rows.append({key: value for key, value in row.items() if key not in ('observed_at', 'expires_at')})
    if len(rows) != len(VALUES) or {row['channel'] for row in rows} != set(VALUES):
        raise ValueError('complete unique room context required')
    payload = {'values': sorted(rows, key=lambda row: row['channel']), 'phaseIndex': phase}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


class PlayerRoomRenderer:
    def __init__(self, full_render, screen, artwork, *, scene_sha256, backend_sha256, allow_fixture=False,
                 backend='rust', native_executable=None):
        if (allow_fixture is not True or not callable(full_render) or type(screen) is not MonitorScreenRenderer
                or type(artwork) is not PreparedPlayerArtwork or screen._binding[:2] != (scene_sha256, backend_sha256)):
            raise ValueError('explicit matching diagnostic room/screen/artwork components required')
        self._full, self._screen, self._artwork = full_render, screen, artwork
        self._scene, self._backend = scene_sha256, backend_sha256
        self._display = DisplayTransform(backend=backend, native_executable=native_executable)

    def __call__(self, snapshot, observed_now, elapsed, playback):
        plan = render_plan(snapshot, observed_now)
        if plan['observations']['monitors.soldering']['value'] != 'music':
            return self._full(snapshot, observed_now, elapsed)
        context = monitor_context_digest(snapshot['records'], elapsed)
        if context != self._screen._binding[2]:
            raise ValueError('no prepared screen for this exact room/time context')
        colour = plan['observations']['cheerlights.color']['value']
        texture = self._artwork.texture(playback, cheerlights_color=colour if colour.startswith('#') else None)
        if texture is None:
            raise ValueError('no prepared artwork for the produced audio')
        region = self._display.display(self._screen.render(texture, scene_sha256=self._scene,
            backend_sha256=self._backend, context_sha256=context))
        image = self._full(snapshot, observed_now, elapsed)
        if not isinstance(image, np.ndarray) or image.dtype != np.uint8 or image.shape != (1080, 1920, 3):
            raise ValueError('matching complete RGB room frame required')
        output = image.copy()
        output[530:578, 468:542] = region
        return np.frombuffer(output.tobytes(), np.uint8).reshape(1080, 1920, 3)

    def close(self):self._display.close()

    def __enter__(self):return self

    def __exit__(self, *_):self.close()


class LightingPlayerRoomRenderer:
    """Diagnostic full-frame handoff with off-writer monitor lighting.

    Caller owns full renderer, admitted region and artwork. Close this adapter
    before the region. Exact phase restrictions remain enforced by the region.
    """
    def __init__(self, full_render, region, artwork, *, allow_fixture=False,
                 native_executable=None, clock=None, autostart=True):
        if (allow_fixture is not True or not callable(full_render)
                or type(region) is not MonitorLightRegion or type(artwork) is not PreparedPlayerArtwork
                or type(autostart) is not bool):
            raise ValueError('explicit admitted diagnostic room/region/artwork required')
        self._full, self._region, self._artwork = full_render, region, artwork
        self._display = DisplayTransform(backend='rust', native_executable=native_executable)
        self._started = self._closed = False
        self._clock = time.monotonic if clock is None else clock
        self._retained = None
        self.presentation_state = 'room'
        try:
            self._preparer = MonitorLightingPreparer(region, **({} if clock is None else {'clock': clock}))
            self._artwork_preparer = ArtworkPreparer(artwork,prefetch=True)
        except Exception:
            self._display.close()
            raise
        if autostart:
            self.start()

    def start(self):
        if self._started or self._closed:
            raise RuntimeError('monitor player cannot restart')
        try:
            self._preparer.start()
            self._artwork_preparer.start()
            self._started = True
        except BaseException:
            self.close()
            raise
        return self

    def prepare(self, snapshot, observed_now, elapsed, playback=_NO_PLAYBACK):
        version = self._preparer.request(snapshot, observed_now, elapsed)
        if playback is not _NO_PLAYBACK:
            plan = render_plan(snapshot, observed_now)
            colour = plan['observations']['cheerlights.color']['value']
            self._artwork_preparer.request(playback, cheerlights_color=colour if colour.startswith('#') else None)
        return version

    def __call__(self, snapshot, observed_now, elapsed, playback):
        try:
            return self._frame(snapshot, observed_now, elapsed, playback)
        except Exception:
            # Invalid contexts, failed workers and missing artwork cannot keep
            # a retained patch available to a later request.
            self._retained = None
            raise

    def _frame(self, snapshot, observed_now, elapsed, playback):
        # Validate the NEW source/context/phase before considering retention.
        # No worker waits or provider disk reads occur on the paced writer.
        self.prepare(snapshot, observed_now, elapsed, playback)
        if self._preparer.failure is not None or self._artwork_preparer.failure is not None:
            raise ValueError('monitor preparation failed')
        prepared = self._preparer.selection()
        artwork = self._artwork_preparer.selection()
        current = prepared is not None and artwork is not None
        playback_key = player_artwork_key(playback)
        if current:
            region = self._display.display(self._region.render(artwork.texture, snapshot, observed_now, elapsed,
                                                              prepared=prepared))
            plan = render_plan(snapshot, observed_now)
            deadlines = [row['expires_at'] for row in plan['observations'].values() if 'expires_at' in row]
            valid_until = self._clock() + (min(deadlines)-observed_now)/1000
        else:
            retained = self._retained
            if (retained is None or artwork is None and retained[2] != playback_key
                    or retained is not None and self._clock() >= retained[3]):
                if artwork is None:
                    raise ValueError('no prepared artwork for the produced audio')
                raise ValueError('no still-valid monitor lighting for the produced audio')
            region, previous_snapshot, _, valid_until, previous_lighting = retained
            # The old observations must ALSO remain supported and unexpired.
            # This does not change the region's current-generation render gate.
            self._region._weights(previous_snapshot, observed_now, elapsed)
            if artwork is not None:
                # New audio-clock text can use old STILL-VALID lighting. The
                # region checks the old observations against its owned response;
                # neither metadata nor a current-generation claim is substituted.
                region = self._display.display(self._region.render(artwork.texture,
                    previous_snapshot,observed_now,elapsed,prepared=previous_lighting))
        if region.shape != (48, 74, 3):
            raise ValueError('qualified spherical monitor dimensions required')
        fused = type(self._full) is MotionFrameRenderer
        image = (self._full.render_with_patch(snapshot, observed_now, elapsed, (468, 530, region))
                 if fused else self._full(snapshot, observed_now, elapsed))
        if not isinstance(image, np.ndarray) or image.dtype != np.uint8 or image.shape != (1080, 1920, 3):
            raise ValueError('matching complete RGB room frame required')
        if fused:
            output = image
        else:
            output = image.copy()
            output[530:578, 468:542] = region
            # Freeze the owned fallback frame without another full RGB copy.
            output.setflags(write=False)
            output = np.frombuffer(memoryview(output).toreadonly(), np.uint8).reshape(1080, 1920, 3)
        if self._preparer.failure is not None or self._artwork_preparer.failure is not None:
            raise ValueError('monitor preparation failed during composition')
        if self._clock() >= valid_until:
            raise ValueError('monitor preparation expired or superseded during composition')
        if current and (self._preparer.selection() is not prepared or self._artwork_preparer.selection() is not artwork):
            raise ValueError('monitor preparation expired or superseded during composition')
        if artwork is not None:
            patch = np.frombuffer(region.tobytes(), np.uint8).reshape(48,74,3)
            self._retained = (patch, copy.deepcopy(snapshot) if current else previous_snapshot,
                playback_key, valid_until, prepared if current else previous_lighting)
        self.presentation_state = 'room' if current else 'room-updating'
        return output

    def stop_workers(self, *, timeout=2.):
        # Stop both even if one times out. All providers/pipes stay owned until
        # BOTH are stopped; the enclosing graph must not continue resource close.
        deadline = time.monotonic() + timeout if type(timeout) in (int, float) else 0
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite shutdown wait required')
        failures = []
        for worker in (self._preparer, self._artwork_preparer):
            try:worker.close(timeout=max(0., deadline-time.monotonic()))
            except Exception:failures.append(True)
        if failures:
            raise RuntimeError('monitor workers still own components; pipes retained safely')

    def close(self):
        if self._closed:return
        self.stop_workers()
        self._display.close()
        self._retained = None
        self._closed = True

    def __enter__(self):return self

    def __exit__(self, *_):self.close()
