# Native compositor prototype

GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk:
https://cheerlights.com/live/

## Explicit canonical monitor mips

An optional `mip_mode: "canonical"` in the diagnostic native-player manifest
selects the canonical sampler. Omission retains the legacy `gpu` model; unknown
modes reject and a canonical failure never silently falls back. All existing
scene/geometry/phase/backend/asset bindings and fixture-only admission remain.

This kernel uses `--diagnostic-canonical-monitor-stdio` and `ARMTX002`. Its bounded
configuration adds a separate256-entry canonical mip decode table before the
existing thresholds. Rust generates mip bytes using that table and the exact
reference quantization boundaries, then filters with the independently measured
GPU upload decode. The legacy `ARMTX001` protocol remains unchanged.

`export-room-monitor-sampling.mjs ... --canonical-artwork` supplies original
prepared player bytes to both GPU reference and native comparison, avoiding
inexact browser canvas readback. `check-room-prepared-monitor.py CAPTURE REPORT
--native ABSOLUTE_BINARY` retains both measurements and failures. Two current
exact-context references pass the original one-display-level error bound.
Neither this proof nor the optional loader establishes a continuous monitor
atlas, combined audio/room encoding, resource qualification or live deployment.
The normal interactive page still uses its existing canvas display.

`scripts/pack-room-native-player.py CAPTURE PRIVATE_OUTPUT_PARENT --native
ABSOLUTE_BINARY --wardrobe-pose open --max-asset-bytes BYTES` packages detached
arrays only after both canonical native references pass. It binds the original
player source, scene, room geometry, exact phase, GPU backend and each file hash.
It then loads the real native workers and checks both prepared images against
their original GPU inputs/references, including the neutral/dynamic CheerLights
indicator handoff. Its private `pack-check.json` records actual file-loaded
results and worker shutdown. A successful package still covers only that exact
context; it does not permit mixing a different-source/preset motion pack.

## Compositor overview

Dependency-free Rust port of the linear sparse compositing core. Keeps ordered
premultiplied RGBA, signed source-bound radiance changes, seam wrapping, dirty
reset and the existing ACES/sRGB transform. Three.js MIT attribution remains in
`../../public/THIRD_PARTY_NOTICES.txt` and must accompany distributions.

This is **not** a production asset loader, general room renderer or live sender.
The private-pipe diagnostic requires `--diagnostic-stdio`; it does not fetch files,
read MQTT, operate devices, select music or transmit to YouTube. The caller owns
source/asset admission, observed-state freshness and timing. Its context token is
a mismatch guard, not a cryptographically verified background digest. Never feed
arbitrary public input directly into this trusted application interface.

The reference layer-validation and overlapping-radiance guards remain. Do not
call a fixed-cohort benchmark full-room integration. Do not claim lower memory,
20fps or a speedup without actual comparable container/cgroup results including
encoding, audio, process/pipe copies, startup and all children.

Cargo has no external dependencies; build/test with `--offline`. Use a separate
private target directory. The currently available compiler is rustc1.99.0.
For CT105, qualify a portable x86-64 static-runtime build rather than using the
laptop's native CPU instructions or assuming its libc matches the guest.

## Reproduce the bounded tests

From the project root, choose a private `CARGO_TARGET_DIR`, then:

```sh
RUSTFLAGS='-C target-feature=+crt-static -C target-cpu=x86-64' cargo test --offline --release --manifest-path native/room-compositor/Cargo.toml
RUSTFLAGS='-C target-feature=+crt-static -C target-cpu=x86-64' cargo build --offline --release --manifest-path native/room-compositor/Cargo.toml
AMBIENT_NATIVE_COMPOSITOR="$CARGO_TARGET_DIR/release/ambient-room-compositor" python3 -m unittest discover -s test -p test_room_native_compositor.py
```

`scripts/compare-room-native.py` takes `--native`, `--capture` and `--report`.
It verifies saved capture sizes/digests, compares base/tall-lamp frames against
Python and fails on any display-byte difference. Saved states are synthetic
diagnostic inputs to actual room captures, not observed household events.

`scripts/qualify-room-native.py` takes those arguments plus `--backend`
(`python` or `rust`), `--media` (accepted original audio/video), and `--output`.
Run each backend separately under identical guest CPU/memory/task limits.
It invokes the unchanged actual PyAV writer offline, at1080p20, for four seconds,
with a once-per-second lamp change and the same static-generation cache for
both backends. It checks all80 decoded frames, nonzero decoded audio, records
requested generations and actual cgroup counters. It never uses credentials,
MQTT or a network target. Output files/reports must be new private paths.

The Python adapter currently creates a reference compositor during validation,
and the wire protocol resends layer pixels on changes and returns full RGB
frames. Neither is an allocation-free production API. Startup, pipe copies and
the Rust child count toward whole-unit resources. The fixed-cohort diagnostic
does not qualify pets, monitors, weather, printer parameters or other contexts.
See `docs/STATUS.md` for measured results and remaining acceptance boundaries.

## Selected backend

`NativeRoomRenderer` now owns native preparation/writer components and joins
workers before closing their pipes. It reuses `RoomStreamSession` for the one
observer/audio/encoder lifecycle. The strict `--room-config` entrypoint is
currently synthetic, offline-only, paced1080p and requires an explicit binary
and both holding images. File loading supports motion, an optional diagnostic
tall-lamp status overlay and an exact-phase prepared player screen. Arbitrary
contexts, continuous monitor coverage and live admission remain incomplete.
Synchronous buffer views avoid redundant bytes copies; cropped/strided inputs
still pack exact little-endian wire bytes. Decoder storage cannot be reused
until its current pipe write finishes. Existing transaction guards remain.

The optional `status` field in an offline runtime config is a `{file, sha256}`
reference to an `ambient-room-native-status-assets` schema1 manifest. It requires
`synthetic_fixture: true`, matching `scene_sha256` and `geometry_sha256`, and
`backend_sha256` equal to the canonical sorted compact JSON hash of `graphics`.
Its `motion`, `reference`, `unknown`, `unavailable` and `projection` fields are
also exact `{file, sha256}` references, resolved relative to that manifest.
Status layers are90×210×4 little-endian float16, with opaque/absent alpha and
zero RGB in absent pixels; projection weights are33×106×4 little-endian float32.
Existing native validators check these arrays and the complete320-phase region
motion. The graph requires the measured1920×1080 camera. Changed/mismatched
assets fail rather than falling back; partial assembly closes owned native
children. This envelope does not qualify its images, other lamps, aggregate
container memory, continuous encoding or production use.

An optional `player: {file, sha256}` selects a schema1
`ambient-room-native-player-assets` manifest. It requires `synthetic_fixture`,
the same scene/geometry/backend fields as status, plus `context_sha256`,
`seconds`, `count`, `arrays`, `artwork` and `player_source_sha256`. The monitor
context hashes all18 configured values at that exact20Hz phase; another context
is refused. `arrays` contains hashed local files with these little-endian types:
`u/v/lod` float32[count], `base/coefficient` float32[count,3],
`transfer` float64[256], `x/y` int32[count], `black_cube` float16[1024,1024,3],
and `projection` float32[48,74,4]. Their combined raw size must fit the supplied
payload allowance. `artwork` references an existing prepared-artwork JSON
manifest; its own source/PNG checks remain active. No runtime artwork generation
or Python filtering fallback is introduced. Partial assembly closes its files
and native children.

For offline encoding with seasonal PCM, provide both `--everyday-playlist DIR`
and `--christmas-playlist DIR`. Each directory contains an existing
`playlist.json` and digest-bound `playlist.wav`. These flags are rejected outside
the offline native path. A configured player requires both; its now-playing
metadata comes from the PCM already produced by the writer, not elapsed wall
time or requested mode. Both file-backed sources close after writing/failure.
This does not prove composition/recording rights or qualify a live broadcast.

The current monitor captures are diagnostics, not a phase-complete parameterised
atlas. The captured music preset must also match its full-room motion geometry;
do not rewrite a hash or substitute a printing-preset room to make it load.
Actual matching room assets, complete-phase image checks and sustained combined
video/audio/container qualification remain necessary before live use.

A short actual motion-only native encode produced80 distinct frames and AAC.
A20s test produced400 distinct frames but approached the2s guard (1.838s lag)
and hit512MiB. The copy-removal candidate then failed that guard at2.008s under
the same100% CPU quota. These are not sustained20fps acceptance or speedup.
See `docs/STATUS.md`. Never use post-exit systemd MemoryPeak for a unit whose
real cgroup has disappeared; capture its actual counters before workload exit.

Alex selected Rust after the container comparison. The exact-state and animated
asset loaders now default to Rust in source. Supply the deployment's approved
absolute executable path and close the child explicitly:

```python
with assets.compositor(native_executable=approved_executable) as compositor:
    image = compositor.render(layers, elapsed)
```

Missing or failed Rust executables are errors, never silent Python fallback.
Offline qualification tools select `backend='python'` explicitly when they need
the reference compositor's internal scene-linear buffer. This default is not a
claim that the deployed complete room has switched or passed full-room acceptance.

## Animated lighting bands

Motion and scene-linear region writers now send hash-admitted compressed LZ4
blocks to Rust (`CompressedMotionCorrection`, private record opcode5). The
dependency-free safe decoder bounds input/output by admitted band geometry,
checks literal/match/offset/final-length rules, then reconstructs exact LEf64
values for the unchanged ordered accumulator and finite/range guards. No file
path, credential or observation enters this protocol. Parent payload hashes and
transactional abort/commit remain mandatory. Explicit Python comparisons retain
the existing OS liblz4 path. Expanded f32/f64 records remain supported; there is
no silent old-binary or decoder fallback.

All201 room Python tests and13 regular Rust tests pass. Sixteen saved full-room
frames match the prior Python report exactly, including their scene/motion/
reference identities. A subsequent actual20s container encode passed400 moving
1080p20 frames and continuous AAC, zero holding and0.306s maximum lag. Its real
cgroup still hit512MiB through file-cache pressure, no OOM. No sustained complete
room, corrected-scene/general-state or live qualification is claimed. See status.

`MotionLightResponse` now also defaults to Rust with `native_executable=...`.
Use it as a context manager or call `close()` when its writer ends. Its native
child accepts no files, network input or state: Python retains source/fixture,
payload digest, decompression, exact-context and freshness admission. The Rust
`MotionBand` kernel adds ordered signed f64 coefficient corrections to an
absolute reference and applies ACES/sRGB only to exactly changed pixels.
Negative intermediate terms may cancel; invalid final radiance is rejected,
never clipped. It does not chain one animation phase onto the previous phase.

The private `--diagnostic-band-stdio` protocol has a distinct `ARBAND01` handshake,
then bounded1920x32 RGB bands with at most28 coefficient records. Baseline values
and corrections are f64. Records use explicit add/commit/abort operations; an
asset error at a known record boundary discards the partial private band and
acknowledges reset before the original exception is returned. Transport and
commit failures close the child. No silent restart or Python fallback occurs.

`scripts/compare-room-motion-native.py` runs either backend on the same saved
motion/reference manifests and actual scene-source bytes. Compare its ordered
frame hashes across reports. Initial local coverage is16 real saved room renders
(four poses, four lighting settings) with byte-identical results. Both took
about4.5s, so this is not evidence of an overall speedup. That first check covered
the motion kernel only. The combined reference/motion results follow below.
Experimental scene-linear status regions now also use Rust by default, with
an explicit executable and separate writer/preparer pipes. No fixed-context
check qualifies the corrected room, arbitrary states, full-room encoding or a
live broadcast.

## Measured projection and scene-linear regions

`LinearRegionMotionResponse` uses ordered native f64 correction accumulation,
then retains the parent's finite/nonnegative/HalfFloat-range check and immutable
float32 output. Its writer does not share the preparation worker's pipe. Eight
native tests repeat the independent corruption, freshness, range and retained
frame checks and verify distinct child ownership. Sixteen saved 210x90 region
renders at four poses/lighting settings match the explicit Python reference
byte-for-byte. The short local Rust run was slower (0.1259s versus 0.0718s);
this is numerical evidence, not a performance improvement or container test.

`MonitorProjector` and `CubeStatusProjector` now default to native measured-weight
projection. An explicit `backend='python'` selects the comparison reference;
otherwise callers must provide an absolute `native_executable` and own `close()`
or use the context manager. Camera coordinates and measured backend weights
remain unchanged. Python gathers texels; Rust performs the ordered four-term
float32 sum. The private pipe uses `--diagnostic-project-stdio`, `ARPRJ001` and
`ARPREADY`; requests contain bounded sample/weight arrays and return immutable
RGB float32 values. Invalid input terminates the child without restart/fallback.

Seven new Python tests cover selection, byte-exact float16/float32 projection,
cropped footprints, binding/range refusal, immutable retained output, malformed
wire input, shutdown and the existing monitor-screen composition checks. Six
saved monitor cases across three contexts produce identical reports with Rust
and Python projection. Existing browser-reference differences remain at most
two displayed levels; this port does not remove that reconstruction error.
These captures use older source8c6bc18c..., not the corrected room. The diagnostic
checker accepts `check(..., native_executable=ABS_PATH)` for this comparison.

The projection-only build passed10 regular Rust tests (one exhaustive test intentionally
ignored in ordinary runs),158 Python room tests and18 original reference-light/
motion tests. The earlier container report below applies only to its recorded
binary, not this new projection build. Monitor texture mip/filter math and final
status/player display integration were still unported in that build; the next
section records their progress. No production admission or sender change follows
from these tests.

## Monitor filtering and writer display conversion

`MonitorTextureSampler` now defaults to Rust with an explicit executable. Its
source/backend/context admission and immutable owned inputs remain in Python;
its measured upload transfer, ordered four-texel mip reduction, byte storage,
bilinear filtering, LOD blend and base/coefficient response run in Rust. Both
float32 and float64 transfer storage are retained, including mixed-precision
parameters. Static measured coordinates stay in the parent. Python remains an
explicit reference backend, never an error fallback.

Monitor mip encoding uses its original `1/2.4` exponent and ties-to-even byte
rounding, not the room display curve. Exact byte-transition thresholds are
derived from the unchanged NumPy expression at initialization. The finite
`scripts/check-monitor-mip-quantizer.py --exhaustive-f32` check passed all
1,065,353,217 positive float32 bit patterns from zero through one. Separate dense
boundary/random checks cover float64; they are not exhaustive float64 proof.
Retain this qualification when changing NumPy/target math. Signed zero maps to
black, not to the maximum encoded byte; regression tests cover that edge case.

The monitor diagnostic pipe uses `--diagnostic-monitor-stdio`, `ARMTX001` and
`ARMTXRDY`. Immutable bounded configuration is sent once; each request then sends
only a 640x360 RGB texture. Rust returns immutable float32 response samples.
Configuration and final radiance are validated; a failed child closes without
restart or fallback. This is still a trusted-parent diagnostic protocol.

`DisplayTransform` reuses native reference-band display conversion for the final
player/status patches. Both writer adapters now select Rust by default and own
that child's close/context manager; they do not close externally owned full-room,
screen or preparer components. The final transform retains the original accepted
float16/float32 inputs, including projected values slightly above HalfFloat max.

The build now passes11 regular Rust tests,185 room Python tests and18 original
light/motion tests. Ten new filtering tests and17 display/writer tests are included.
Six saved monitor cases with prepared artwork give identical full checker reports
for Python and Rust filtering/projection/final display. The screen patch matches
its independent reference path and leaves the rest of the full frame unchanged.
Existing prepared-artwork error stays within1 byte level and spherical error
within2. These older-source fixtures are not current-room/general-state support.
No complete encoder/container/audio/YouTube qualification follows. Item1 remains
open until complete runtime wiring and appropriate assets/resource checks pass.

## Reference-light preparation

The selected Rust motion path now also prepares reference lighting in Rust.
`IncrementalLightResponse` accepts an explicit backend; standalone offline
reference checks retain Python, while the Rust motion pipeline passes its Rust
selection and executable through. A separate lazy native child belongs to the
preparation worker, not the writer. Join that worker before closing the motion
renderer. Both children are closed by the motion owner's `close()`.

Reference accumulation streams source float32 coefficients without expanding
them to float64 in Python. Rust converts and accumulates in ordered float64.
Intermediate negative values return privately to the parent for the original
whole-frame rebase/final-validation rule; they are never clipped or displayed.
Only a fully validated linear candidate is mapped and committed. Source hashes,
bounded LZ4 decoding, frozen snapshots and stale-state guards remain in place.

The reference wire variant uses `--diagnostic-reference-stdio`, `ARREF001` and
`ARRREADY`. Add operations support f64 or source f32; commit returns intermediate
f64 values, and a separate display operation maps the validated full band.
Bulk owned-byte writes avoid a second response buffer/per-byte iteration.

Output conversion uses exact float32 output-code thresholds derived from the
original sRGB function, not an approximate gamma table. Ordinary tests cover
all255 code boundaries and100,000 sampled values. The explicit exhaustive test
also checked all1,065,353,217 nonnegative float32 values through1.0 with zero
different codes on the qualified build. Run that finite check when changing
the quantizer/toolchain/target math implementation:

```sh
cargo test --offline --release --manifest-path native/room-compositor/Cargo.toml exact_srgb_codes_for_every_nonnegative_f32_through_one -- --ignored --nocapture --test-threads=1
```

After copy/quantizer corrections, the actual CT105 combined reference/motion
core matched Python on16 saved renders, under100% CPU/512MiB/swap0/tasks32.
Python6.2534s versus Rust6.5145s; actual cgroup memory peaks254996480 versus
234168320bytes, no OOM/max events. This demonstrates numerical correctness and
lower measured memory, NOT a speedup, sustained encoding or full-room support.
The source is still the older frozen720cccfd... scene, not the corrected room.
