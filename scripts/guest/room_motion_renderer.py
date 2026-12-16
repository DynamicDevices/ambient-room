# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Connect one already loaded, exact-context motion cohort to RoomFrameSource.

Not a complete room catalogue: unsupported contexts fail instead of substituting
the available pets fixture. Caller owns the validated asset loader, one started
lighting preparer, source digest, resource allowance and shutdown. This adapter
starts no worker or context loading, and performs no network/device operation.
The delegated compositor still reads/decompresses its normal phase payloads.
"""
import math
import time

from room_animation_assets import _digest
from room_compositor import render_plan
from room_light_response import LIGHT_CHANNELS, response_key


class MotionFrameRenderer:
    def __init__(self, motion, preparer, *, expected_scene, wardrobe_pose,
                 clock=time.monotonic, allow_fixture=False):
        # These are trusted prepared application components, not untrusted wire
        # objects. Their private reference/phase metadata is the existing loader
        # ownership interface; this does not replace that loader's hash checks.
        reference = motion._reference
        if (not _digest(expected_scene) or reference.scene_sha256 != expected_scene
                or not _digest(reference.geometry_sha256)
                or type(allow_fixture) is not bool
                or type(motion.synthetic_fixture) is not bool
                or motion.synthetic_fixture and not allow_fixture
                or motion.complete_cycle is not True
                or tuple(motion._phases) != tuple(range(320))
                or motion._external_preparation is not True
                or wardrobe_pose not in ('open', 'closed')
                or not callable(clock)
                or not callable(getattr(motion, 'render_selection', None))
                or not callable(getattr(preparer, 'request', None))
                or not callable(getattr(preparer, 'selection', None))):
            raise ValueError('complete source-bound detached motion and prepared worker required')
        self.motion, self.preparer, self.clock = motion, preparer, clock
        self.geometry = reference.geometry_sha256
        self.wardrobe_pose = wardrobe_pose
        self.presentation_state = 'holding'

    def render_with_patch(self, snapshot, observed_now, elapsed, patch):
        return self(snapshot, observed_now, elapsed, rgb_patch=patch)

    def __call__(self, snapshot, observed_now, elapsed, *, rgb_patch=None):
        self.presentation_state = 'holding'
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError('finite nonnegative video time required')
        plan = render_plan(snapshot, observed_now)
        # A tall-lamp unknown/unavailable observation adds visible status artwork
        # in the original scene. An on/off response basis cannot invent that
        # artwork or silently paint it as observed off. Other missing light
        # variants also require explicit qualification, not guessed substitution.
        powers = [plan['observations'][channel]['value'] for channel in LIGHT_CHANNELS]
        if any(value not in ('on', 'off') for value in powers):
            raise ValueError('unknown lighting needs qualified status artwork')
        pose = plan['wardrobe'] if plan['wardrobe'] in ('open', 'closed') else self.wardrobe_pose
        if response_key(snapshot, observed_now, pose) != self.geometry:
            raise ValueError('no prepared assets for this complete room context')
        deadlines = [row['expires_at'] for row in plan['observations'].values()
                     if 'expires_at' in row]
        tick = self.clock()
        if (not deadlines or type(tick) not in (int, float) or not math.isfinite(tick)
                or min(deadlines) <= observed_now):
            raise ValueError('fresh caller-derived lighting lifetime required')
        valid_until = tick + (min(deadlines) - observed_now) / 1000
        mask = sum((value == 'on') << index for index, value in enumerate(powers))
        color = plan['observations']['cheerlights.color']['value']
        version = self.preparer.request(mask, color, valid_until=valid_until)
        selected = self.preparer.selection()
        # A still-valid prior reference keeps the room moving during a new
        # light request. Present it as updating, never as the current lights.
        # Missing/expired/error references retain the original failure gates.
        if (selected.failure is not None
                or selected.requested is None or selected.frame is None
                or selected.requested.version != version
                or type(selected.current) is not bool
                or selected.current != (selected.frame.request.version == version)
                or selected.requested.mask != mask
                or selected.requested.color != color.lower()):
            raise ValueError('valid matching lighting request not prepared')
        # All320 exact phases are required at construction, not a two-pose loop.
        index = math.floor((elapsed % 16) * 20 + 1e-8) % 320
        patch_args = {} if rgb_patch is None else {'rgb_patch': rgb_patch}
        image = self.motion.render_selection(selected, index, clock=self.clock, **patch_args)
        self.presentation_state = 'room' if selected.current else 'room-updating'
        self.wardrobe_pose = pose  # Last successfully drawn model pose only.
        return image
