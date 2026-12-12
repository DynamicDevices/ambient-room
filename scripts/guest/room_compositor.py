#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""CPU sparse spherical compositing core; no network, controls or credentials.

Offline exports must supply correctly lit, occlusion-masked original scene
assets. This core is not, by itself, a qualified full-room asset set or sender.
It composites only changed rectangular regions rather than running a browser
or shading the whole 3D room for every video frame.
"""
from dataclasses import dataclass
import hashlib
import math
import re

import numpy as np

from room_state import VALUES, record


def render_plan(snapshot, now):
    """Project a validated wire snapshot without retaining old device state."""
    if (type(now) not in (int, float) or not math.isfinite(now)
            or type(snapshot) is not dict or set(snapshot) != {'schema', 'records'}
            or type(snapshot['schema']) is not int or snapshot['schema'] != 1 or type(snapshot['records']) is not list
            or len(snapshot['records']) > len(VALUES)):
        raise ValueError('invalid room snapshot')
    records = {}
    for raw in snapshot['records']:
        parsed = record(raw, now)
        if not parsed or parsed['channel'] in records:
            raise ValueError('invalid or duplicate room observation')
        # Expired progress, colour and temperature must not survive as current.
        records[parsed['channel']] = parsed if parsed['expires_at'] > now else {
            'channel': parsed['channel'], 'value': 'unknown'}
    records = {channel: records.get(channel, {'channel': channel, 'value': 'unknown'}) for channel in VALUES}
    values = {channel: row['value'] for channel, row in records.items()}
    printers = {}
    for name in ('a1', 'h2c'):
        row = records['printers.' + name]
        progress = row.get('progress') if row['value'] in ('printing', 'paused', 'complete') else None
        printers[name] = {'state': row['value'], 'progress': progress,
                          'moving': row['value'] == 'printing'}
    race = values['scalextric.mode'] == 'on'
    christmas = values['christmas.mode'] == 'on'
    color = values['cheerlights.color']
    color = color if isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color) else None
    temperature = records['heating.temperature']
    numeric = type(temperature['value']) in (float, int)
    return {
        'observations': records,
        'lights': {name: values['lights.' + name] for name in ('tall', 'small', 'soldering', 'ceiling')},
        'outside': {'time': values['outside.time'], 'weather': values['outside.weather']},
        'monitors': {name: values['monitors.' + name] for name in ('working', 'soldering')},
        'printers': printers,
        'pets': {name: values[name + '.presence'] == 'present' and not race for name in ('panda', 'riley')},
        'christmas': christmas, 'race': race, 'rug': not race,
        'wardrobe': values['wardrobe.door'],
        'heating': {'demand': values['heating.demand'],
                    'temperature': temperature['value'] if numeric else None,
                    'unit': temperature.get('unit') if numeric else None},
        'cheerlights': {'shelf': color, 'tree': color if christmas else None,
                        'collar': color if christmas and values['panda.presence'] == 'present' and not race else None},
    }


@dataclass(frozen=True)
class Sprite:
    """Offline occlusion-masked RGBA frames in spherical output coordinates.

    Layers are passed in reviewed back-to-front order. Door silhouettes must
    cover printer pixels, and race/rug selection must be resolved by the plan.
    Source alpha is straight, not premultiplied. A sprite may cross longitude's
    seam, but must remain inside latitude and at most one sphere wide.
    """
    frames: np.ndarray
    x: int
    y: int
    fps: float = 20
    tint: str | None = None

    def __post_init__(self):
        if (not isinstance(self.frames, np.ndarray) or self.frames.dtype != np.uint8
                or self.frames.ndim != 4 or self.frames.shape[3] != 4
                or any(size <= 0 for size in self.frames.shape)
                or type(self.x) is not int or type(self.y) is not int
                or type(self.fps) not in (int, float) or not math.isfinite(self.fps)
                or not 0 < self.fps <= 20
                or self.tint is not None and (not isinstance(self.tint, str)
                    or not re.fullmatch(r'#[0-9a-fA-F]{6}', self.tint))):
            raise ValueError('invalid sparse sprite')


class SparseCompositor:
    def __init__(self, width=1920, height=1080):
        if (type(width) is not int or type(height) is not int
                or not 0 < width <= 1920 or not 0 < height <= 1080):
            raise ValueError('invalid bounded output dimensions')
        self.width, self.height = width, height
        self.output = np.empty((height, width, 3), dtype=np.uint8)

    def render(self, background, sprites, seconds):
        if (type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0
                or not isinstance(background, np.ndarray) or background.dtype != np.uint8
                or background.shape != self.output.shape):
            raise ValueError('invalid sparse composition input')
        # The returned view is owned by this renderer and valid until its next
        # call. The encoder must consume it synchronously, never enqueue it.
        np.copyto(self.output, background)
        for sprite in sprites:
            if not isinstance(sprite, Sprite):
                raise ValueError('validated sprite required')
            _, h, w, _ = sprite.frames.shape
            if w > self.width or sprite.y < 0 or sprite.y + h > self.height:
                raise ValueError('sprite exceeds spherical output')
            source = sprite.frames[int(seconds * sprite.fps) % len(sprite.frames)]
            x = sprite.x % self.width
            first = min(w, self.width - x)
            self._blend(source[:, :first], x, sprite.y, sprite.tint)
            if first < w:
                self._blend(source[:, first:], 0, sprite.y, sprite.tint)
        return self.output

    def _blend(self, source, x, y, tint):
        h, w, _ = source.shape
        target = self.output[y:y+h, x:x+w]
        rgb = source[:, :, :3].astype(np.uint16)
        if tint is not None:
            color = np.array([int(tint[i:i+2], 16) for i in (1, 3, 5)], dtype=np.uint16)
            rgb = (rgb * color + 127) // 255
        alpha = source[:, :, 3:4].astype(np.uint16)
        target[:] = (rgb * alpha + target.astype(np.uint16) * (255 - alpha) + 127) // 255


# ACES matrices/fit adapted from Three.js (MIT), whose copyright and licence
# are retained in public/THIRD_PARTY_NOTICES.txt. Keep these aligned with the
# pinned Three.js shader, not an unrelated approximate filmic curve.
_ACES_INPUT = np.array([[.59719, .35458, .04823], [.076, .90834, .01566],
                        [.0284, .13383, .83777]], dtype=np.float32)
_ACES_OUTPUT = np.array([[1.60475, -.53108, -.07367], [-.10208, 1.10813, -.00605],
                         [-.00327, -.07276, 1.07602]], dtype=np.float32)


def display_rgb(linear, exposure=1.05):
    """The room's ACES/sRGB output transform, applied after linear blending."""
    if (not isinstance(linear, np.ndarray) or linear.shape[-1:] != (3,)
            or linear.dtype not in (np.float16, np.float32)
            or not np.isfinite(linear).all() or (linear < 0).any()
            or type(exposure) not in (int, float) or not math.isfinite(exposure)
            or not 0 < exposure < np.finfo(np.float32).max / 65504):
        raise ValueError('finite nonnegative linear light and exposure required')
    # einsum without optimize avoids handing tiny 3x3 transforms to a BLAS
    # thread pool: the service is explicitly bounded to one CPU quota.
    try:
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            value = np.einsum('...j,ij->...i', linear.astype(np.float32), _ACES_INPUT, optimize=False)
            value *= np.float32(exposure / .6)
            value = (value * (value + .0245786) - .000090537) / (value * (.983729 * value + .432951) + .238081)
            value = np.einsum('...j,ij->...i', value, _ACES_OUTPUT, optimize=False)
    except FloatingPointError as error:
        raise ValueError('linear display transform overflow') from error
    np.clip(value, 0, 1, out=value)
    # NumPy's SIMD float32 power kernels can differ by one ULP between CPUs,
    # enough to cross an 8-bit rounding boundary. Evaluate power in float64,
    # then round to float32 before the existing float32 multiply/subtract.
    # Keep the exponent rounded to float32, exactly as in the Rust transform.
    power = np.float_power(value, np.float32(.41666)).astype(np.float32)
    value = np.where(value <= .0031308, value * 12.92, power * 1.055 - .055)
    return np.floor(value * 255 + .5).astype(np.uint8)


@dataclass(frozen=True)
class LinearSprite:
    """Premultiplied scene-linear RGBA, before ACES/sRGB display mapping."""
    frames: np.ndarray
    x: int
    y: int
    fps: float = 20
    tint: str | None = None

    def __post_init__(self):
        if (not isinstance(self.frames, np.ndarray) or self.frames.dtype not in (np.float16, np.float32)
                or self.frames.ndim != 4 or self.frames.shape[3] != 4
                or any(size <= 0 for size in self.frames.shape)
                or not np.isfinite(self.frames).all() or (self.frames < 0).any()
                or (self.frames[:, :, :, 3] > 1).any()
                or type(self.x) is not int or type(self.y) is not int
                or type(self.fps) not in (int, float) or not math.isfinite(self.fps) or not 0 < self.fps <= 20
                or self.tint is not None and (not isinstance(self.tint, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', self.tint))):
            raise ValueError('invalid linear sprite')
        if np.any((self.frames[:, :, :, 3:4] == 0) & (self.frames[:, :, :, :3] != 0)):
            raise ValueError('zero-alpha sprite light must be premultiplied to zero')


@dataclass(frozen=True)
class RadiancePatch:
    """Signed scene-linear difference from an exact background/cohort capture.

    Includes changed coverage AND changed cast shadows. Independent patches
    may be combined only when their affected rectangles are disjoint. Interacting
    objects must be exported together as one cohort, not added speculatively.
    The background digest is a context mismatch guard, not an authority proof.
    """
    frames: np.ndarray
    x: int
    y: int
    background_sha256: str
    fps: float = 20

    def __post_init__(self):
        if (not isinstance(self.frames, np.ndarray) or self.frames.dtype != np.float32
                or self.frames.ndim != 4 or self.frames.shape[3] != 3
                or any(size <= 0 for size in self.frames.shape) or not np.isfinite(self.frames).all()
                or type(self.x) is not int or type(self.y) is not int
                or type(self.fps) not in (int, float) or not math.isfinite(self.fps) or not 0 < self.fps <= 20
                or not isinstance(self.background_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', self.background_sha256)):
            raise ValueError('invalid radiance patch')


class LinearSparseCompositor:
    """Reset/tone-map only dirty rectangles; static background is prepared once."""
    def __init__(self, background, exposure=1.05):
        if (not isinstance(background, np.ndarray) or background.ndim != 3
                or background.shape[2] != 3 or not 0 < background.shape[0] <= 1080
                or not 0 < background.shape[1] <= 1920):
            raise ValueError('bounded RGB background required')
        self.base_display = display_rgb(background, exposure)
        self.base = background.astype(np.float32).copy()
        self.background_sha256 = hashlib.sha256(self.base.astype('<f4',copy=False).tobytes()).hexdigest()
        self.working = self.base.copy()
        self.output = self.base_display.copy()
        self.height, self.width = background.shape[:2]
        self.exposure, self.dirty = exposure, []

    def render(self, sprites, seconds):
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError('finite frame time required')
        sprites=tuple(sprites)
        regions=[]
        for sprite in sprites:
            if not isinstance(sprite,(LinearSprite,RadiancePatch)):
                raise ValueError('validated linear sprite or radiance patch required')
            _, h, w, _=sprite.frames.shape
            if w>self.width or sprite.y<0 or sprite.y+h>self.height:
                raise ValueError('linear layer exceeds spherical output')
            if isinstance(sprite,RadiancePatch) and sprite.background_sha256!=self.background_sha256:
                raise ValueError('radiance patch belongs to another background')
            x=sprite.x%self.width;first=min(w,self.width-x)
            rectangles=[(x,sprite.y,first,h)]
            if first<w:rectangles.append((0,sprite.y,w-first,h))
            for other,prior in regions:
                if not isinstance(sprite,RadiancePatch) and not isinstance(other,RadiancePatch):continue
                if any(ax<bx+bw and bx<ax+aw and ay<by+bh and by<ay+ah
                       for ax,ay,aw,ah in rectangles for bx,by,bw,bh in prior):
                    raise ValueError('overlapping radiance changes require a jointly qualified cohort')
            regions.append((sprite,rectangles))
        for x, y, w, h in self.dirty:
            self.working[y:y+h, x:x+w] = self.base[y:y+h, x:x+w]
            self.output[y:y+h, x:x+w] = self.base_display[y:y+h, x:x+w]
        self.dirty = []
        for sprite in sprites:
            _, h, w, _ = sprite.frames.shape
            frame = sprite.frames[int(seconds * sprite.fps) % len(sprite.frames)]
            x = sprite.x % self.width
            first = min(w, self.width - x)
            apply=self._add if isinstance(sprite,RadiancePatch) else self._blend
            tint=None if isinstance(sprite,RadiancePatch) else sprite.tint
            apply(frame[:, :first], x, sprite.y, tint)
            if first < w:
                apply(frame[:, first:], 0, sprite.y, tint)
        for x, y, w, h in self.dirty:
            self.output[y:y+h, x:x+w] = display_rgb(self.working[y:y+h, x:x+w], self.exposure)
        return self.output

    def _blend(self, source, x, y, tint):
        h, w, _ = source.shape
        source = source.astype(np.float32)
        rgb = source[:, :, :3]
        if tint is not None:
            color = np.array([int(tint[i:i+2], 16)/255 for i in (1, 3, 5)], dtype=np.float32)
            color = np.where(color <= .04045, color / 12.92, ((color + .055) / 1.055) ** 2.4)
            rgb = rgb * color
        target = self.working[y:y+h, x:x+w]
        target[:] = rgb + target * (1 - source[:, :, 3:4])
        self.dirty.append((x, y, w, h))

    def _add(self, source, x, y, _tint):
        h,w,_=source.shape
        self.working[y:y+h,x:x+w]+=source
        self.dirty.append((x,y,w,h))
