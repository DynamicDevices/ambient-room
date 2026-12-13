# Full-room streaming renderer — local work in progress

SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — https://cheerlights.com/live/

The live sender still chooses four lamp compositions. None of the following
local work has replaced it or qualified the full room in the container.

## Rendering path

Use the existing original Three.js model to export spherical backgrounds and
small animated RGBA layers offline. In the lightweight guest, select the latest
typed observation, composite only changed rectangular regions, synchronously
encode each frame, and retain the original gentle AAC soundtrack and pacing
guard. Do not add a browser/GPU or weaken isolation to make rendering work.

`scripts/guest/room_compositor.py` provides a full-eighteen-channel render plan,
the initial display-space core and a scene-linear sparse compositor. The
display-space core is not suitable for the actual HDR room's object edges.
The linear core blends premultiplied light before ACES/sRGB display mapping and
resets/tone-maps dirty rectangles, not the entire sphere on each frame.
It preserves unknown and
unavailable observations, drops expired progress/temperature/colour, and handles
animation frames, back-to-front occlusion order, tint and longitude seam wrap.
The caller must consume its reusable output synchronously, not queue frames.

Only loopback `?capture=room` exposes the typed offline capture API. It supports
the complete sphere and named object layers; no home/feed connection is opened.
Other room objects write depth without painting into the selected layer.
Shadow maps are baked with original materials before export. Translucent
foreground materials attenuate layer light/coverage without painting themselves
into it. An explicit
ACES/sRGB readback path preserves display colour and straight-alpha edges;
normal target readback otherwise bypasses the display tone mapping. A separate
linear export preserves HDR premultiplied RGBA in little-endian half-floats,
including an explicit exposure value. This keeps full1080p readback inside the
existing capture pipe response bound. Full-scene
materials, background and shadow settings are restored after every export.

## Evidence so far

- The cube-region motion pack now uses the existing native loader's exact
  `ambient-room-motion-light-response` schema-6 type. An explicit recovery path
  preserves a failed candidate's original manifest and reuses its phase payloads;
  it admits only the exact old-header/reference/phase plan and rechecks capture
  provenance through the loader. Two selected poses pass 24 held-out lighting
  comparisons within one display level. Four pack-plan/recovery tests and thirteen
  status-cube tests pass. These are partial diagnostic fixtures, not a complete
  status cycle, guest qualification or live acceptance.
- The separate complete 320-pose lighting reference qualification passes all
  3,840 comparisons within one display level for the preceding implementation.
  Its subsequent one-CPU local
  motion/lighting/encoding trial failed the unchanged two-second lag guard after
  131 frames. Full-cycle real-time acceptance remains open. The live sender was
  not interrupted or replaced, and a failed partial encode is not a full-cycle
  performance measurement.
- The motion loader now copies, accumulates and validates only the union
  rectangle of each band's active correction blocks, not the whole frame width.
  Block order, every signed coefficient, immutable reference ownership and
  per-block digest/length/finite checks remain unchanged. Eight motion-lighting
  and ten adapter tests pass. A paired 48-case comparison with a hash-verified
  in-memory reconstruction of the preceding implementation is byte-identical;
  fresh full-reference qualification now passes all320 poses/3840 cases within
  one display level. The dependent local trial encoded and decoded all320
  ordered phases at1080p/20fps, with all eight lighting generations represented.
  Combined CPU cost was1.0548 CPU-seconds per video second on one CPU; maximum
  lag1.9232s approached the unchanged2s guard and maximum request-to-write was
  1.8969s. The finite16-second trial completed, but provides no sustainable
  one-CPU headroom or target-cgroup acceptance. Audio packet order, listener and
  live acceptance remain open. A separate profile of seven post-warmup lighting
  preparations used2.5869 CPU-seconds, with accumulation and display mapping
  prominent; profiling is not a corrected paced trial.
- `scripts/guest/room_region_motion.py` reuses native motion manifest/phase
  validation and the off-writer lighting snapshot/freshness protocol to produce
  scene-linear small-region pixels before status composition/projection. It
  requires explicit diagnostic admission and caller-owned region/backend
  binding; dimensions are bounded to the measured 210×90 region. Seven tests
  cover independent coefficients, immutable ownership, expiry during rendering,
  invalid snapshots, malformed/corrupt payloads and negative/overflow refusal.
  Actual assets pass 24 background cases across two poses. Independent actual
  projected unknown/unavailable captures pass 24 status cases across those two
  poses within one display level. Subsequent independent raw-background checks
  pass3840 cases across all320 poses. A separate complete tall-lamp projected
  status batch also passes3840 cases across320 poses in its fixed context.
  These do not extend the room-frame handoff beyond its two sampled poses or
  qualify another fixture/context, constrained guest or live video. The live
  adapter's unknown-state refusal remains unchanged.
- Eleven compositor tests plus existing transport/relay tests: 30 Python tests.
- The 32 focused scene/transport Node tests and browser bundle build pass.
- Isolated Brave exercises all eighteen synthetic channels, disconnect and
  unavailable modes, exports a sphere and Panda layer, and checks that exporting
  a layer does not change a subsequent full-frame capture.
- `scripts/check-room-layer-pixels.py` compares actual opaque layer pixels to
  the full spherical reference and writes a cropped sprite. It does not claim
  full alpha/shadow/light-spill reconstruction acceptance.
- The absent-Panda layer must be fully transparent. Apply depth-only masking to
  all material-bearing primitives, including carpet points, not just meshes;
  otherwise unrelated pixels leak into the layer. The tested preview Panda
  crop is 43×35 pixels and its opaque pixels exactly match the full reference.
- Comparing actual full-frame reconstruction exposed a remaining defect.
  Display-space blending had a maximum channel error of117 in the640×360
  preview. Linear blending reduced it to42, with localized partial-coverage
  differences caused by projecting/filtering the background and alpha layer
  separately. The Python transform differs by at most2 from the corresponding
  half-float GPU reference in this fixture. These are diagnostics, not acceptance
  tolerances or proof that the full-resolution pipeline is correct. Opaque
  alignment and alpha transparency alone are insufficient.
- `scripts/check-room-compositor.py` measures a fixed synthetic 1080p workload,
  without encoding; `--linear` measures the corrected working-space core. It
  is not a forecast of the actual asset workload or proof
  of performance on the guest. Keep machine-specific numbers in private evidence.

## Still required before cutover

### State-to-motion connection, not a complete catalogue

`guest/room_motion_renderer.py` connects an already validated complete320phase
motion cohort and its started lighting preparer to `RoomFrameSource`. It checks
the frozen scene and complete nonlighting room-context key before requesting
lighting; printer progress, monitors, weather, pets, modes, heating and wardrobe
cannot silently inherit the available fixture's values. Light/RGB changes use
the current prepared generation without blocking the writer. Missing readiness
or a missing context selects the existing holding path. The adapter starts no
worker and performs no context loading; native phase reads/decompression remain
inside the delegated motion compositor.

Ten prepared-component tests pass. One actual1920×1080 phase through the native
loader/preparer/adapter/frame-source path exactly matches the existing standalone
compositor, and changing a printing observation to unavailable refuses reuse
before drawing. The actual worker stopped cleanly. The diagnostic fixture needs
explicit opt-in; default production admission rejects it. This is native handoff
evidence, not a full-cycle paced test, guest resource qualification or live feed.

Only one exact context is connected here, not all requested room combinations.
Unknown/unavailable ordinary lamps require qualified status artwork: in
particular, the source tall-lamp model displays a status label, so an on/off
basis cannot truthfully substitute off. These variants, context coverage and
the actual sender/website integration remain required. Do not deploy the pets
fixture as a complete room renderer or treat holding cards as feature delivery.

`export-lamp-status-proof.mjs` and `check-lamp-status-proof.py` establish a
limited artwork proof without rebuilding the frozen scene: tall off, unknown
and unavailable at1.25seconds, all ordinary lights off, CheerLights unknown.
Each status patch occupies106×33 pixels (3,235 changed pixels,41,976 bytes),
reconstructs the full displayed capture with maximum error0 and leaves no stale
label when removed. The actual cropped labels were visually checked. The
checker rejects inconsistent state records, changed non-lamp values, exposure,
phase, source identity or capture paths/digests; four exporter and six checker
tests pass. Explicit optional phase/mask/colour arguments permit additional
finite diagnostics without silently accepting the manifest's own settings.

Two further three-state captures isolate combined other-lamp/RGB lighting
(phase1.25,mask14,#83c5ff) and animation (phase9.75,mask0,unknownRGB) on the same
frozen scene/backend. Each context's own signed patches reconstruct exactly and
remove cleanly. The baseline delta does NOT transfer: all3,235 changed label
pixels differ in the lit case, and39 differ at the later pose. Transplanting it
predicts negative light (5pixels/minimum-0.3936767578125 for lighting;
9pixels/minimum-1.08740234375 for motion). No display metric was fabricated by
clipping those predictions. Production background binding would reject them.
Thus a static status delta is unsuitable; status composition must account for
the current background, projection/coverage and any occlusion. These few captures
do not establish an alternative parameterization or complete state coverage.
Keep the adapter's unknown-state guard until qualified artwork supports runtime
states; these patches are diagnostic, not a production status atlas.

### Diagnostic tall-lamp motion/status handoff

`guest/room_status_motion_renderer.py` wraps a prepared `MotionFrameRenderer`
without changing its production guard. Explicit diagnostic admission connects
the complete cube-region motion response, its already-started lighting preparer,
status compositor and backend-bound projector. It preserves the original state
records: only internal illumination sees off for an explicit fresh unknown or
unavailable tall lamp, and no frame returns unless its status artwork is ready.
Missing/stale observations, another unknown lamp or another room context still
refuse rendering. Known on/off removes the status overlay. The caller owns both
workers and one writer; this stage starts no thread, loader, encoder or network.

Eleven focused tests pass. Actual native motion/status/room-frame handoff matches
24 independent projected reference regions across two poses within1 display
level, leaves all other full-frame pixels unchanged and returns immutable room
frames. Both generation/freshness checks run again after status composition.
This does not qualify every pose/context, small-lamp artwork, encoder performance,
aggregate memory, guest resources or live playback. The extra full-frame copy and
second preparer need measured acceptance before production; a component handoff
is not a full-room catalogue or a reason to interrupt the current sender.
Output assembly now joins unchanged byte views and the small status region into
one immutable output rather than making an intermediate mutable full-frame copy.
Both statuses equal independent copy-and-replace reconstruction byte for byte;
the actual24-case reference handoff still passes. Removed allocation is not a
whole-sender memory measurement, and strided full-frame inputs are refused.

### Separate status coverage diagnostic

`lamp-status-layer.mjs` instruments a digest-bound in-memory copy of the frozen
bundle's offline layer table only; the live bundle is neither rebuilt nor
overwritten. The offline capture helper exposes this option explicitly, records
the served digest separately from original scene identity, and retains its
isolated Brave profile, hardware-backend requirement, sandbox and180second
deadline. Default callers retain the original bundle/full-frame16-bit format.
Four focused tests cover exact injection, rejection, float-region bounds and
missing bindings. Existing pipe tests and lamp-fixture tests also pass.

`export-lamp-status-coverage.mjs` proves one actual full off capture unchanged,
then exports separate premultiplied status colour/alpha in three contexts. The
absent label is fully transparent; composition has maximum displayed error2,
with1–2 pixels beyond1 per status/context. This remains a failed diagnostic
against its existing one-level comparison, not qualified runtime artwork.

`export-lamp-status-float-region.mjs` retains float32 values in the exact
106×33 status rectangle instead of attempting an overlarge full-frame32-bit
pipe response. Actual full/coverage region captures in the same three contexts
show identical status layers but still maximum displayed error2 (1–2pixels
beyond1). Increasing precision alone therefore does not fix the remaining
background/coverage interaction. These are region comparisons, not full-frame
or whole-cycle acceptance. Investigate compositing before spherical filtering;
do not manufacture acceptance by clipping or broadening a comparison threshold.
No production loader or adapter guard has been changed by these diagnostics.

### Native pre-projection status component

The region exporter also supports an explicit `--cube-region` diagnostic: a
210×90 crop of the1024-pixel -Z cube face, read before spherical filtering. It
does not change cube precision or the scene rendering. Fifteen actual cube
captures bind the same three contexts/full/label variants. At this stage the
status alpha is binary, and composing on the cube reconstructs the original
cube exactly in all six status cases. This separates status composition from
projection sampling rather than blaming serialization precision: the earlier
float32-region experiment still used the original HalfFloat cube target.

`guest/room_status_cube.py` now implements that measured operation with explicit
fixture admission, exact scene/nonlighting-context binding, valid lamp masks,
immutable owned assets/output, nonnegative finite values and opaque-or-absent
coverage. Unknown/unavailable require tall light emission off, not a fictional
observed-off record. Known states remove the label using the current background.
Five component tests pass. Actual native handoff with the captured assets proves
all six cubes exact, immutable output and clean removal. This is a fixed-region
diagnostic component, not a production loader or a complete status atlas.

Independent CPU bilinear projection of an untouched reference cube has the same
maximum displayed error2 as the composed cube. An explicit8-bit fractional-weight
trial reduces baseline/motion errors to1 but leaves one pixel beyond1 in the lit
case. Neither sampler is fully qualified; no fitted search or relaxed threshold
is claimed. Exact cube composition therefore does not close projection, full-
frame/context/cycle, motion-loader integration, guest or viewer acceptance.

The sampler mismatch above is resolved for the sampled region by
`export-lamp-status-sampling-map.mjs`. It renders independent one-hot parity
texels into the existing cube, then uses the unchanged projection shader to
measure its actual four weights per output pixel. It neither fits room colours
nor searches fractional-bit settings. The map binds original scene, separately
instrumented source, graphics backend and exact fixed region. It is not a
general asset loader or a backend-independent sampling rule.

`CubeStatusProjector` in `guest/room_status_cube.py` now owns immutable measured
weights and lookup indices, validates source/backend/finite inputs and projects
the composed cube region. Nine native component tests and six instrumentation
tests pass. Actual native composition → projection → display transform matches
every captured output pixel exactly in all six status/context cases, with
immutable outputs and label removal retained. No comparison threshold changed.
The earlier guessed analytic filters remain recorded failures, not prerequisites
to rerun. Missing current-state cube-background access, broader contexts/phases,
full-frame integration, guest pacing and website/YouTube acceptance still prevent
production admission; `MotionFrameRenderer`'s guard remains unchanged.

### Parameterized current lighting for the status background

`export-lamp-cube-light-response.mjs` captures one pose of the existing28-basis /
12-held-out lamp/RGB design in the same fixed cube region. Its optional
`--status-references` path captures12 independent actual spherical references
for unknown/unavailable tall status with the other lamps/RGB varied. Those
reference states are not used to fit the background response.

`pack-lamp-cube-response.py` compiles the existing28-plane polynomial into the
existing native frozen-response format with explicit210×90 dimensions. It
validates complete unique cases, scene/geometry/light records and raw digests,
then round-trips compressed coefficients and tests the actual loader. All12
held-out background combinations have maximum displayed error0–1, with no
pixels beyond1. This is one pose, not a cube-motion catalogue.

`CubeLightingBackground` prepares current linear cube pixels from that validated
response off the writer path. It rejects mismatched geometry/source/phase,
invalid lamp parameters and nonfinite/negative/overflowing light, and returns
independently owned immutable HalfFloat pixels. Thirteen native component tests
and three exporter tests pass. Actual native preparation → label composition →
measured projection → display is compared with the12 independent GPU references:
maximum displayed error0–1, no pixels beyond1, immutable outputs throughout.
This establishes parameterized lighting at the sampled pose, not arbitrary
weather/pet/printer contexts, all320 phases, motion integration, constrained
guest operation or viewer delivery. The runtime unknown-state guard remains.

### Joint radiance proof, not a delivered atlas

Object-only alpha composition still fails at actual production resolution
(maximum display error37); it omits changed shadows and filtered coverage.
Exporting the complete interacting cohort with/without its motion instead gives
signed RGB differences in scene-linear light. Negative values are essential for
shadows and removed objects. A patch is valid only for its exact background,
camera, exposure, geometry and lighting. Overlapping radiance rectangles are
rejected: do not independently add interacting objects without a joint proof.

`scripts/pack-room-motion-proof.py` packs finite synthetic pets/race captures
into disjoint64×64 tiles. `scripts/check-room-motion-proof.py <atlas-directory>`
checks file digests, immutable decoded arrays, background binding, bounds and
exact reconstruction of all four frames against the original full scenes.
Both cases pass with zero additional linear/display error against the CPU
reference transform. The separate GPU-vs-CPU half-float transform diagnostic
still has maximum display error2; do not conflate these comparisons.

The checker encodes120 actual frames per case with single-thread libx264 and
decodes/counts them with ffprobe:1920×1080 H.264,20fps,120frames. This local
unpaced diagnostic excludes audio, live state changes, networking and guest
containment. Its four animation phases are sampled at2Hz, not evidence of
smooth20Hz animation. Peak RSS from resource.getrusage is a process high-water
mark (children may inherit the parent's pre-exec high-water), not aggregate
simultaneous resident memory or proof of the sender's512MiB cgroup limit.
The diagnostic loader is not a live catalogue loader and must not admit these
fixture manifests to a live sender. Thirty-seven focused Python tests pass,
including corrupted/hash, shape/type, nonfinite, pickle, traversal, symlink
and immutable-data cases. Keep machine-specific performance in private evidence.

`scripts/guest/room_assets.py` now supplies the separate schema2 exact-state
loader. It requires the caller's frozen scene/state digests and actual asset
allocation allowance, checks NPY headers before decoding, rejects duplicate or
extra fields, bounds geometry, rejects overlapping tiles and uses immutable
bytes-backed data. Fixture mode is explicitly opt-in. The canonical state key
omits timestamps but retains all effective observations, numeric units/progress
and an explicit last wardrobe model pose when its observation is unknown.
Forty-four focused Python tests pass. Both real diagnostic cohorts also pass
reconstruction and encoding through this loader, with default fixture denial.
This is not a complete catalogue: continuously varying RGB, progress and
temperature cannot practically be covered by enumerating exact-state captures.
Parameterized visuals/lighting need their own full-reference proofs. Audit
hidden material-history dependencies before claiming the key fully describes
unknown-state rendering.

Capture manifests now record the digest of the actual bundle served by the
isolated capture process. The packer must not infer capture identity from a
later source file. The expanded motion-plus-lighting proof exceeded its browser
deadline. Separating lighting preserved23 complete frames before its deadline;
a checksum-verified resume captured only the three missing frames and passed.
The current capture script checkpoints atomically, records complete fixture
values/phase/source, verifies saved checksums/context and refuses incompatible
resumes. Incomplete receipts are not factorization evidence. Preserve bounded
jobs and recover valid outputs instead of extending deadlines or blind retries.

### Measured light and colour response

The complete fixed-pose1080p/shadow-enabled diagnostic tested all16 lamp masks:
an all-off linear background plus four lamp contributions reconstructs every
mask within one display-channel step, with no pixels differing by more than1
against the same CPU display transform of full reference captures. These tests
keep the other observations and CheerLights colour fixed.

For RGB, material albedo and a point light can share the input colour, so a
quadratic term in scene-linear colour is needed instead of assuming pure linear
tint. Black plus full/half-intensity primary captures fitted this model; held-out
white, green-cyan and warm RGB references differed by at most0,0,1 display steps.
This separate test keeps all four lamps on. It does NOT prove independently
combining these two bases: lamp illumination on RGB-coloured material can add
cross terms. Moving geometry, weather, print progress, temperature and mode
coverage also remain unqualified. Do not turn a single-pose result into a live
atlas or an arbitrary-colour/whole-room acceptance claim.

Unknown CheerLights previously stopped emission but retained the prior albedo,
creating hidden history in an apparently identical state key. The current source
now resets invalid/missing colour to neutral unlit material, black emission and
zero light intensity, with tests for history independence and reconnection on
all three targets. Local build and50 focused room/capture Node tests pass.

A shadow-map reuse experiment produced identical full1080p frames in two
contexts, but the measured capture times did not improve. It was removed, not
enabled as an unproved optimization. Its receipt is diagnostic history only.

### Practical export and seamless motion

Use the existing host's graphics acceleration for finite offline captures when
it is available within the approved environment; never disable a sandbox, change
device permissions or install a guest browser/driver to obtain it. The optional
`--native-gpu` checks the actual room WebGL renderer rather than treating a launch
flag as proof. Backend details are recorded with capture receipts. The guest
still composites/encodes on CPU; faster exports are not real-time guest proof.

The private CDP pipe formerly concatenated, measured and rescanned a growing
base64 reply on every incoming chunk. It now scans each byte once, joins a
completed frame once and decodes UTF8 only after framing. It retains the32MiB
bound including NUL, rejects malformed/oversize messages, and fails pending and
future requests on child/pipe failure. Tests include fragmented UTF8, multiple
responses, a production-sized22MiB reply and negative cases. A complete repeated
44-frame native capture passed after the repair; machine-specific timings stay
in private evidence.

`public/room-animation.js` supplies a sixteen-second period without quantizing
visible browser movement to video frames. Character harmonics, blinking, rain,
printer movement, heat wisps and racing now meet at that period. Cars keep their
monotonic lap counts while their geometry repeats. `--production --loop-proof
--native-gpu` checks complete spherical endpoints for pets/Christmas/both printers
and for racing/storm/closed wardrobe; both are byte-identical with shadows.
Only phases0and16 are checked in that export. The intended20fps/320-frame cycle
needs a separate complete export and encoded-playback qualification.

`scripts/export-room-animation.mjs` now captures original synthetic pets or race
fixtures at all320 phases, in bounded resumable jobs. The source digest, actual
graphics backend, complete fixture and checksums are frozen in `capture.json`.
Every frame is packed as lossless signed float32 differences in disjoint64-pixel
grid tiles; the packer verifies exact full-scene reconstruction before saving it.
An incomplete capture cannot be finalized. These two fixtures are not a full
live-state catalogue or a parameterized lighting/progress/temperature solution.

`scripts/guest/room_animation_assets.py` implements a one-decoded-frame cache.
It requires exact scene/state/background digests, rejects fixtures by default,
and checks strict metadata, unique aligned tiles, finite immutable pixels and
flat non-symlink files. The zlib decoder bounds expansion to the derived tile
size and rejects incomplete/trailing/concatenated streams. Replacing a frame
releases the previous cache; callers retaining returned views own that memory.
The caller's byte allowance covers asset payloads, not aggregate sender memory.
Actual compositor/encoder cgroup qualification remains required.

`scripts/finalize-room-animation.py` checks all320 reconstructed full-frame
hashes against capture receipts and performs a finite local1080p/20fps H.264
encode/decode. Its receipt explicitly separates local CPU/process measurements
from guest memory, audio, visual and live acceptance. It never deploys assets
or grants the sender permission to use a synthetic fixture.

Both complete320-phase pets and race fixtures pass exact full-frame reconstruction
and real local1080p/20fps H.264 encode/decode. Reference hashing runs separately
from compositor/encoder CPU timing because it is an offline qualification cost,
not live-sender work. On this host `getrusage` inherits a launcher's pre-exec
high-water mark; `/proc/PID/status` gives per-executable Linux memory figures.
The proof records those and per-frame observed Python/encoder RSS sums, explicitly
not aggregate guest cgroup acceptance. Full-state qualification remains
open; the production loader continues to reject these synthetic fixtures.

The next finite diagnostic includes joint ordinary-lamp/CheerLights terms:
background, independent lamps, linear/quadratic RGB and lamp-times-RGB. Unknown
CheerLights uses a separate neutral unlit background/light basis, not active
black or the last colour. `export-room-light-interactions.mjs` captures28 basis
and12 held-out full scenes at each selected context/pose. Its checksum-bound
resumable files include per-strip identities; `check-room-light-interactions.py`
hashes the exact strips decoded and reports errors and negative predictions.
Model-maths tests are not evidence of full-scene agreement or a live runtime.

Both selected contexts now have complete40-frame full-scene diagnostics: pets
at1.25s and race/storm/closed wardrobe at9.75s. Each context's twelve held-out
combined-light/colour/unknown cases differs by at most one display-channel step,
with no negative predicted channels. This qualifies only the recorded poses,
contexts and comparisons, not a complete moving/parameterized state catalogue.
Two fixture-design Node tests and three independent-polynomial Python tests pass.
No live source or container configuration was changed.

### Bounded parameterized lighting component — frozen poses only

`pack-room-light-response.py` compiles the response into34 bounded horizontal
strips, with exact source/geometry/pose identity. `FrozenLightResponse` accepts
lamp masks and validated RGB/unknown values, restores one strip at a time and
returns an immutable display frame. It caches unchanged parameters and rejects
fixtures by default. It is explicitly not a moving full-room runtime. Printer
progress, weather, pets, modes and the frozen phase remain in its context rather
than being silently ignored to pick a convenient asset.

Actual local tests compare twelve lamp/colour transitions against the original
full captures and encode/decode240 frames at1080p/20fps. A zlib version retained
the reference match but was too slow. Profiling located the bulk of transition
cost in decompression. Merely switching to the existing system LZ4 decoder did
not improve the workload; reusing its private bounded output workspace removed
repeated large allocations/copies and produced a measured improvement. Returned
display frames do not alias that mutable workspace. Historical failed and
corrected proofs remain distinct; neither is actual guest acceptance.

LZ4 is accessed through the existing authenticated amd64 Ubuntu OS library, not
a downloaded Python package. Native lengths, output capacity and exact expansion
are checked; assets remain hash-bound and non-symlinked. Its availability/version
must be checked on the actual guest before using that path. No dependency was
installed and no guest or security setting was changed for this local test.

The improved frozen-pose component is still too slow to block the20fps writer
on a lighting rebuild. Prepare transitions separately while retaining honest
observation timestamps and newest-state ordering, then qualify actual pacing,
lag guard, moving geometry and resource limits. A low average CPU number or
an unchanged-frame cache does not close those gates. Fifteen focused response,
native-codec and independent-polynomial tests pass.

`room_prepare.py` now provides one event-driven worker with one replaceable
pending lighting request. An obsolete completion cannot become current; same-state
freshness updates do not repeatedly cancel work. Expired snapshots invalidate
cached output, errors are sanitized, and close is bounded by the caller. Seven
deterministic event-gated tests cover coalescing, late completion, expiry/recovery,
failure, invalid inputs and shutdown. It does not query HA or run an agent watcher.

A finite paced test pins the local encoder/worker to one CPU and uses the existing
veryfast/two-thread H.264 settings, original gentle AAC packet copying and unchanged
two-second lag guard. Its first run decoded320video frames at20fps and real AAC,
but failed because not all requested lighting generations reached the encoder.
Decoded references show the initial lighting still present at the ends of the
first three requested-change intervals. Moving rebuilds to a thread alone is
therefore not a qualified fix. One-CPU affinity is also not actual guest cgroup
acceptance. Preserve that failed clip/diagnosis rather than blindly rerunning it.

`room_light_incremental.py` implements that correction as schema5:28 separate
term files, each with independently hashed and length-bounded32-row LZ4 blocks.
Only changed weights are decoded; an absolute rebuild is selected when it needs
fewer terms than the delta. Float64 accumulation avoids repeated float32 drift.
Candidate state is committed transactionally, and negative predictions trigger a
stateless rebuild rather than clipping. Source/geometry/phase binding and default
fixture rejection remain mandatory. `split-room-light-response.py` losslessly
converts the existing schema4 coefficients without new captures. Eight additional
tests cover selective reads,500 reversals, cheaper unknown-colour transitions,
corruption rollback and malformed/unsafe assets;27 focused tests pass in total.

The corrected local single-CPU paced trial delivered all eight generations over
320 decoded1080p/20fps frames with the unchanged encoder, input cadence and lag
guard. Maximum request-to-write was1.054s; maximum pacing lag0.0101s; combined
CPU was0.6131s per video second. Observed Python+encoder RSS sum289932KiB is
not a cgroup memory proof. Decoded interval-end frames support the intended
states; the known-colour/unknown pair remains visually close, not independently
unambiguous. Original AAC packet bytes and nonzero decoded audio pass. Exact
cyclic order is false: the original AAC has a negative-PTS1024-sample priming
packet, which FFmpeg omits when looping into its second iteration. Do not call
that exact packet-loop or listener/seam acceptance. Preserve both failed and
corrected receipts privately. Moving geometry, other parameter/context coverage
and actual guest/website/YouTube acceptance remain open; the production loader
must not select this frozen synthetic fixture as a live-room substitute.

### Motion-dependent lighting: adjacent-phase evidence

`export-room-light-interactions.mjs` accepts `--seconds phase` within the existing
sixteen-second cycle. Defaults and all40 reference cases are unchanged; resuming
at a different phase fails the existing exact-context check. The new phase test
checks that only time changes and invalid phases are rejected.

`check-room-motion-light-response.py` compares two complete captures with the
same source, backend and entire non-time context. It compiles each32-row strip,
finds exact nonzero coefficient changes, and losslessly encodes their bounding
rectangles. Differences use float64 to retain signed changes between float32
coefficients; every reconstructed coefficient value must equal the second
capture's independently compiled value. There is no small-change threshold.
It also compares the restored response with all12 actual held-out full scenes.
Three tests cover signed/tiny changes, unchanged strips and unsafe shapes/data.

The pets1.25s→1.30s diagnostic passes:301 cropped blocks,1598403 compressed bytes,
38869968 raw bytes,252831 changed coefficient-pixels across28 terms. All12
held-outs have maximum display error at most1, with no pixels beyond1. This
supports sparse motion-dependent lighting rather than combining motion captured
under one colour with unrelated lamp spill. It does not establish a moving
asset format/loader, complete320-frame cycle, other contexts or bounded20fps
runtime. Next implement that motion-aware loader and measure the actual paced
compositor/encoder before drawing performance conclusions from compressed size.

### Sparse motion loader and bounded runtime trial

`pack-room-motion-light-response.py` checks the anchor's actual compiled
coefficients against the exact reference response, not merely its geometry hash.
It packs per-phase cropped float64 deltas; the root manifest hashes small phase
descriptors, which bind each contiguous payload block's size, geometry and hash.
No complete root is written if packing fails. Synthetic packs remain fixtures.

`guest/room_motion_lighting.py` loads schema6 with an expected root digest and
source/context binding. It allows only exact20Hz indices, validates every band
and per-term rectangle, bounds native decompression and derives its payload
allowance alongside the reference loader. Metadata is loaded per phase, not
all320 expanded block lists at once. Each frame starts from the reference,
so out-of-order requests do not accumulate drift or leave old motion pixels.
All terms in a band are summed before output mapping. Only exactly changed
pixels are tone-mapped; no small-change threshold or light clipping is used.
Candidate output commits after validation and is immutable. Standalone rendering
is single-owner. The explicit detached mode below gives the existing preparer
exclusive reference ownership and uses retained committed snapshots for motion.

Thirty-five focused Python tests pass, including five new loader tests for
independent-reference matching/reversals, default and partial-fixture rejection,
source/reference/budget refusal, failed-transition rollback, malformed geometry,
symlinks, trailing bytes, nonfinite data and negative predicted light. Eight
motion/diagnostic tests were rerun after the exact-dirty-pixel correction.

`check-room-motion-light-runtime.py` compares both poses against24 original
held-out full scenes, then alternates them at20Hz with fixed lighting, original
AAC stream copy and the existing veryfast/two-thread encoder on one CPU affinity.
The first trial stopped after304 frames at2.004s lag. One-frame profiling showed
display mapping consuming0.055s of0.086s while native decode took0.005s, motivating
the exact-dirty-pixel correction. The corrected trial decodes320 H.264 frames at
1920×1080/20fps and751 mono48kHz AAC frames, with maximum lag0.0766s and CPU0.7915s
per video second. All24 raw-reference comparisons remain within one display step,
with no pixels beyond1. Observed Python+encoder RSS sum279716KiB is not cgroup
acceptance. This is deliberately labelled two-phase, fixed-lighting evidence;
do not treat frame count as proof of a smooth320-phase cycle or audio-listener,
concurrent-lighting, full-context, guest, network or live acceptance.

### Prepared lighting while motion runs

`IncrementalLightResponse.snapshot()` exports the committed accumulator through
a read-only buffer without another full-frame allocation. The module freezes
it at commit and never mutates it again; every later transition works on a
separate candidate. The snapshot binds response/source/context, weights, exposure
and display image. This is an ownership contract between trusted application
components, not a sandbox against arbitrary Python code manipulating internals.

The latest-only preparer retains the snapshot alongside the matching image,
including same-state freshness renewals. `detach_lighting_preparation()` transfers
exclusive reference-renderer ownership to that worker; mixed standalone writes
are then refused. The motion writer consumes a selection and its snapshot,
never the worker's mutable current-reference pointer. It checks matching
identities/weights and checks selection freshness both before and after
composition. Payload accounting includes one extra retained writer generation;
the diagnostic's256MiB asset allowance is not a change to the actual512MiB sender
cgroup, whose acceptance remains untested.

Event-gated tests commit newer worker lighting before releasing its completion,
while the motion writer repeatedly verifies the old published snapshot's pixels.
They also cover read-only buffer retention across reversals, renewal, expiry
during composition, invalid snapshots and insufficient retained-generation
allowance. Thirty-eight focused Python tests cover the combined components.

With `--lighting-changes`, the finite motion diagnostic requests the same8
lighting states2s apart while alternating the2 captured poses at20Hz. An early
trial passed, but the final-expiry-guard candidate then failed at96 frames with
lag2.007s; do not treat the early pass as robust qualification. A one-frame
profile found the RGB-axis dirty-mask reduction consuming0.012s of0.052s.
Three exact channel comparisons replace that reduction without a threshold.
The corrected candidate delivered all8 generations, decoded320 H.264 frames and
751 AAC frames, with maximum request-to-write1.873s and pacing lag0.529s. Combined
CPU0.9475s per video second leaves narrow headroom. Observed RSS sum321400KiB is
not target cgroup acceptance. All24 raw-reference comparisons remain within1
display level. Retain the failed and corrected receipts and exact implementation
hashes; no unchanged stress reruns, stronger performance claim or deployment is
justified. Complete motion/context/parameter coverage and actual constrained
website/YouTube/audio/360 acceptance remain open.

### Bounded cycle packing and recovery

The motion packer checkpoints its exact reference, anchor and ordered capture
plan, together with each completed phase's metadata/payload identity. It yields
between phases after150s within the existing180s process guard; `--resume` accepts
only an owned candidate under its anchor, with the same plan. Completed files
are checked with bounded streaming hashes. Newly generated files are published
without overwriting conflicts, including recovery when a phase was committed
before its progress checkpoint. A finalized root is never a resume target.
Partial temporary files are not treated as completed output.

Metadata-only capture discovery does not claim raw-file verification. During
actual compilation, every decoded basis strip still checks its recorded hash,
regular-file type/length and finite opaque radiance. This avoids rereading an
entire large raw cycle at each resume; full reference qualification retains
its default complete-file verification.

Five resume tests cover changed plans, corrupt metadata/payloads, symlinks,
published-bundle refusal, saved ordering and preservation of conflicting output.
A real two-phase packing run yielded after one phase using a controlled clock,
then resumed to the exact earlier manifest hash and payload identities. It did
not simulate a signal kill. The0s pets phase's40 actual captures additionally
pass all12 held-out comparisons (maximum display error1, no pixels beyond1,
zero negative predicted channels). Adding and qualifying the complete320-phase
cycle, other room contexts and continuous parameters remains open.

### Optional full-cycle monitor admission

The native lighting-player asset manifest may include a `cycle` asset record:
`"cycle": {"file": "monitor-cycle/cycle.json", "sha256": "<exact SHA-256>"}`.
The local relative path and manifest hash are checked before native children
start. Omitting it retains phase-zero-only monitor admission; it does not
silently enable motion. A present but invalid cycle refuses loading.

`finalize-room-monitor-cycle.py` packages all320 ordered phase reports, covering
the16-second20Hz cycle and all12 held-out cases per phase (3,840 comparisons).
The runtime revalidates the complete pinned packet against the exact baseline
monitor manifest, scene, nonlighting geometry and graphics backend. Each phase
must have distinct capture provenance, byte-identical sampling/projection arrays
and coefficient planes, and passing held-out spherical AND cube references:
maximum display error at most1 and no channels beyond1. Cube residuals are
explicit required integers, not inferred from a report's pass flag. Baseline
qualification is independently required as well. Incomplete packets, changed
bindings, missing metrics and rehashed failed evidence refuse admission.

This changes runtime phase admission only for that qualified source/context.
It does not bypass unsupported states, context/freshness/expiry checks, fixture
guards, or the real-time lag limit. Capture manifests bind the original raw
projection weights and their correction sidecar, including source, generation,
phase and method; the checker independently derives the corrected bytes.
Existing receipts without these fields require revalidation from saved exact
evidence, not relabelling or automatic recapture.

Source support and metadata tests do not establish an actual completed cycle,
combined writer/encoding, moving title/timer, stereo/audio-clock correctness,
guest resources, viewer playback or YouTube acceptance. Those gates remain
separate and must use the final candidate and its matching scene/wardrobe state.

### Bounded cycle capture catalogue

`export-room-light-cycle.mjs` runs one existing isolated native-Brave capture
session, with a150s work boundary inside the unchanged180s browser guard. It
reuses explicitly named complete seeds, resumes one incomplete phase and records
every saved frame in a source/backend/design-bound catalogue. Completion requires
all320 exact20Hz phases; the catalogue is still a synthetic capture record, not
an approved production atlas. `exportJointLightCapture` shares the original
single-pose capture code, whose CLI behaviour/defaults remain available.

Catalogue metadata uses bounded no-follow regular-file reads; capture parent
directories cannot be symlinks. Checkpoints use unique exclusive temporary files
and atomic replacement. A frame's capture manifest can commit before the cycle
index: forward recovery must reproduce the index's exact prior header and frame-
prefix hash. The capture owner then verifies stored frame data before updating
the index. Changed completed captures and altered old prefixes fail closed.
Eight focused Node tests cover this and the existing phase/basis fixtures.

The first bounded run saved5 complete poses and38/40 captures for another. Its
resume completed that pose, then saved22/40 captures of the next, but exited143
without its expected final summary. The signal's origin is unknown. A bounded
reconciliation found no isolated capture browser left running, and every capture
manifest matched its catalogue hash. This proves retained progress in that
interrupted run, not graceful signal handling or an entire kill-recovery matrix.
Do not blindly restart the failed capture workload. Diagnose/correct termination
handling before continued batch capture. The6 completed poses (0,1,2,3,25,26)
are separately packed and pass72 raw full-render comparisons with maximum error1
and no pixels beyond1. Encoding/pacing/full-cycle and live gates remain open.

Cross-capture shadow reuse was also tested on the native backend and preserved
pixels but did not show a useful speed gain. That experiment was removed; it is
not a dependency, enabled cache or claimed export optimization.

Export and verify the complete original scene atlas, not just Panda. Background
lighting, independent fixture spill, weather/daylight, monitor presets, both
printers/progress, pets, wardrobe transitions, rug/race, heating and all three
CheerLights targets must work together. Correct ordering is necessary but not
sufficient: validate door/furniture occlusion, animated shadows, partial-alpha
edges and changing lighting against full-scene reference captures. Flattened
object layers must not retain an old shadow or erase another light's spill.

Implement validated asset loading and integration with the single sender. Prove
combined compositing/encoding memory, CPU, pacing and latest-state latency on
the actual allowed guest, with no second encoder or loosened lag guard. Resolve
the saved firewall/startup gap and test real broker permissions before rollout.
Then verify actual protected website and YouTube playback/audio/look-around.
Any missing asset, source mapping, runtime test or live acceptance remains open.
