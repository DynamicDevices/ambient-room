# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Own the native renderer graph, not MQTT, codecs, credentials or deployment.

RoomStreamSession remains the observer/audio/single-writer lifecycle owner.
This class assembles its prepared renderer and exclusively owns its workers.
Supplied parts transfer ownership after basic admission. Unsupported contexts
raise normally, so RoomFrameSource can select holding without stale substitution.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from pathlib import Path
import time
from typing import TYPE_CHECKING

from room_animation_assets import _digest
from room_motion_lighting import MotionLightResponse
from room_motion_renderer import MotionFrameRenderer
from room_prepare import LatestLightingPreparer
from room_region_motion import LinearRegionMotionResponse
from room_status_cube import CubeStatusRenderer, CubeStatusProjector
from room_status_motion_renderer import TallLampStatusMotionRenderer
from room_monitor_screen import MonitorScreenRenderer
if TYPE_CHECKING:
    from room_player_artwork import PreparedPlayerArtwork
    from room_monitor_light import MonitorLightRegion


@dataclass(frozen=True)
class StatusParts:
    motion: LinearRegionMotionResponse
    layers: CubeStatusRenderer
    projector: CubeStatusProjector
    backend_sha256: str


@dataclass(frozen=True)
class PlayerParts:
    screen: MonitorScreenRenderer
    artwork: PreparedPlayerArtwork


@dataclass(frozen=True)
class LightingPlayerParts:
    region: MonitorLightRegion
    artwork: PreparedPlayerArtwork


class NativeRoomRenderer:
    def __init__(self, motion, *, expected_scene, wardrobe_pose, native_executable,
                 max_asset_bytes, status=None, player=None, lighting_player=None, allow_fixture=False,
                 clock=time.monotonic, shutdown_timeout=2.):
        if (type(motion) is not MotionLightResponse or motion.backend != 'rust'
                or motion._reference.backend != 'rust' or motion._external_preparation
                or not _digest(expected_scene) or motion._reference.scene_sha256 != expected_scene
                or type(allow_fixture) is not bool or motion.synthetic_fixture and not allow_fixture
                or wardrobe_pose not in ('open', 'closed') or not callable(clock)
                or type(max_asset_bytes) is not int or max_asset_bytes <= 0
                or type(shutdown_timeout) not in (int, float) or not math.isfinite(shutdown_timeout)
                or shutdown_timeout < 0 or native_executable is None
                or not Path(native_executable).is_absolute()):
            raise ValueError('native source-bound unowned motion and explicit runtime bounds required')
        executable = str(Path(native_executable))
        self._native_part(motion._native, executable)
        if str(motion._reference._executable) != executable:
            raise ValueError('matching native reference executable required')
        if status is not None:
            if (type(status) is not StatusParts or not allow_fixture
                    or type(status.motion) is not LinearRegionMotionResponse
                    or status.motion.backend != 'rust' or status.motion._reference.backend != 'rust'
                    or status.motion._external_preparation or type(status.layers) is not CubeStatusRenderer
                    or type(status.projector) is not CubeStatusProjector
                    or not _digest(status.backend_sha256)):
                raise ValueError('explicit native diagnostic status components required')
            self._native_part(status.motion._native, executable)
            self._native_part(status.projector._native, executable)
            if str(status.motion._reference._executable) != executable:
                raise ValueError('matching native region reference executable required')
        if player is not None and lighting_player is not None:
            raise ValueError('select exactly one admitted monitor implementation')
        if player is not None:
            from room_player_artwork import PreparedPlayerArtwork
            from room_player_renderer import PlayerRoomRenderer
            if (type(player) is not PlayerParts or not allow_fixture
                    or type(player.screen) is not MonitorScreenRenderer
                    or type(player.artwork) is not PreparedPlayerArtwork):
                raise ValueError('explicit native diagnostic screen/artwork required')
            self._native_part(player.screen._sampler._native, executable)
            self._native_part(player.screen._projector._native, executable)
        if lighting_player is not None:
            from room_monitor_light import MonitorLightRegion
            from room_player_artwork import PreparedPlayerArtwork
            from room_player_renderer import LightingPlayerRoomRenderer
            if (type(lighting_player) is not LightingPlayerParts or not allow_fixture
                    or type(lighting_player.region) is not MonitorLightRegion
                    or type(lighting_player.artwork) is not PreparedPlayerArtwork
                    or lighting_player.region.manifest['scene_sha256'] != expected_scene
                    or lighting_player.region.manifest['geometry_sha256'] != motion._reference.geometry_sha256
                    or lighting_player.region.manifest['wardrobe_pose'] != wardrobe_pose):
                raise ValueError('exact matching native diagnostic monitor lighting/artwork required')
            for part in (lighting_player.region._sum, lighting_player.region._native,
                         lighting_player.region._projector._native):
                self._native_part(part, executable)
        if (status is not None or player is not None or lighting_player is not None) and (motion.width, motion.height) != (1920, 1080):
            raise ValueError('screen/status patches require the exact1080p camera')

        self.motion = motion
        self._workers, self._owned = [], [motion]
        if status is not None:self._owned.extend((status.motion, status.projector))
        if player is not None:
            self._owned.extend((player.screen._sampler, player.screen._projector, player.artwork))
        if lighting_player is not None:
            self._owned.extend((lighting_player.region, lighting_player.artwork))
        self._started = self._closing = self._closed = False
        self.shutdown_timeout = shutdown_timeout
        self.player = None
        self._lighting_player = None
        try:
            self.preparer = LatestLightingPreparer(motion.detach_lighting_preparation(), clock=clock)
            self._workers.append(self.preparer)
            self.base = MotionFrameRenderer(motion, self.preparer, expected_scene=expected_scene,
                wardrobe_pose=wardrobe_pose, clock=clock, allow_fixture=allow_fixture)
            self._render = self.base
            if status is not None:
                region_worker = LatestLightingPreparer(status.motion.detach_lighting_preparation(), clock=clock)
                self._workers.append(region_worker)
                self._render = TallLampStatusMotionRenderer(self.base, status.motion, region_worker,
                    status.layers, status.projector, expected_backend=status.backend_sha256,
                    allow_fixture=True, native_executable=executable)
                self._owned.append(self._render)
            if player is not None:
                self.player = PlayerRoomRenderer(self._render, player.screen, player.artwork,
                    scene_sha256=expected_scene, backend_sha256=player.screen._binding[1],
                    allow_fixture=True, native_executable=executable)
                self._owned.append(self.player)
            if lighting_player is not None:
                self._lighting_player = LightingPlayerRoomRenderer(self._render,
                    lighting_player.region, lighting_player.artwork, allow_fixture=True,
                    native_executable=executable, clock=clock, autostart=False)
                self.player = self._lighting_player
                self._owned.append(self.player)
            # Existing loader estimates include retained preparation generations.
            # This combined admission estimate is NOT aggregate cgroup acceptance.
            self.payload_peak_bytes = motion.payload_peak_bytes
            if status is not None:self.payload_peak_bytes += status.motion.payload_peak_bytes
            if lighting_player is not None:
                arrays = lighting_player.region.arrays
                # Conservative array/working-generation estimate, NOT measured
                # aggregate RSS/cgroup acceptance or a sum of disk asset sizes.
                linear_bytes = arrays['planes'][0].size * 8
                self.payload_peak_bytes += (sum(array.nbytes for array in arrays.values())
                    + 7*linear_bytes + 8*640*360*4 + 3*1920*1080*3 + 48*74*3)
            if self.payload_peak_bytes > max_asset_bytes:
                raise ValueError('combined motion/region payload exceeds runtime allowance')
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _native_part(part, executable):
        process = getattr(part, 'process', None)
        if process is None or process.args[0] != executable or process.poll() is not None:
            raise ValueError('matching running native component required; no Python fallback')

    def start(self):
        if self._closed or self._closing or self._started:
            raise RuntimeError('native runtime already started or closed')
        try:
            for worker in self._workers:worker.start()
            if self._lighting_player is not None:self._lighting_player.start()
            self._started = True
        except BaseException:
            self.close()
            raise
        return self

    def _active(self):
        if not self._started or self._closing or self._closed:
            raise RuntimeError('native runtime is not active')

    def __call__(self, snapshot, observed_now, elapsed):
        self._active()
        return self._render(snapshot, observed_now, elapsed)

    @property
    def presentation_state(self):
        state = self.base.presentation_state
        if state == 'room' and self._lighting_player is not None:
            return self._lighting_player.presentation_state
        return state

    def render_with_playback(self, snapshot, observed_now, elapsed, playback):
        self._active()
        if self.player is None:
            raise ValueError('no source-bound prepared player for this runtime')
        return self.player(snapshot, observed_now, elapsed, playback)

    def prime(self, snapshot, observed_now, elapsed, *, timeout):
        """One startup request/wait/completion pass, never called per frame.

        Normal writer calls stay nonblocking and label retained lighting updating.
        An unsupported or superseded context still fails after this bounded pass.
        """
        self._active()
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite nonnegative startup wait required')
        deadline = time.monotonic() + timeout
        try:
            image = self(snapshot, observed_now, elapsed)
            if self.base.presentation_state == 'room':
                return image
        except ValueError:
            pass
        for worker in self._workers:
            if worker.selection().requested is not None:
                worker.wait_current(max(0., deadline - time.monotonic()))
        image = self(snapshot, observed_now, elapsed)
        if self.base.presentation_state != 'room':
            raise ValueError('current lighting was not ready before startup deadline')
        return image

    def prime_with_playback(self, snapshot, observed_now, elapsed, playback, *, timeout):
        """Finite startup only; normal render_with_playback never waits."""
        self._active()
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('finite nonnegative startup wait required')
        deadline = time.monotonic() + timeout
        self.prime(snapshot, observed_now, elapsed, timeout=max(0., deadline-time.monotonic()))
        if self._lighting_player is not None:
            self._lighting_player.prepare(snapshot, observed_now, elapsed, playback)
            for worker in (self._lighting_player._preparer, self._lighting_player._artwork_preparer):
                worker.wait_current(max(0., deadline-time.monotonic()))
            artwork = self._lighting_player._artwork_preparer
            if artwork.selection() is not None:
                artwork.wait_prefetched(max(0., deadline-time.monotonic()))
        image = self.render_with_playback(snapshot, observed_now, elapsed, playback)
        if self.presentation_state != 'room':
            raise ValueError('current monitor lighting was not ready before startup deadline')
        return image

    def close(self):
        if self._closed:return
        self._closing = True
        failures = []
        for worker in self._workers:
            try:worker.close(self.shutdown_timeout)
            except Exception:failures.append(True)
        if self._lighting_player is not None:
            try:self._lighting_player.stop_workers(timeout=self.shutdown_timeout)
            except Exception:failures.append(True)
        if failures:
            # Never close a pipe while its preparation thread still owns it.
            # Caller may retry close after that bounded workload has finished.
            raise RuntimeError('native preparation did not stop; pipes retained safely')
        seen = set()
        for component in reversed(self._owned):
            if id(component) in seen:continue
            seen.add(id(component))
            try:component.close()
            except Exception:failures.append(True)
        if failures:raise RuntimeError('native component cleanup failed')
        self._closed = True

    def __enter__(self):return self.start()

    def __exit__(self, *_):self.close()
