# A room that reflects real devices

SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/

## Quiet discovery and replaceable displays

For Alex's Ambient Room baseline, preserve the adopted aim in
`docs/DIGITAL-TWIN-PLAN.md`: a calm, understated digital twin whose real-world
connections reveal themselves gradually. Keep new details inside the room,
not in attention-grabbing overlays. This does not reduce required state,
freshness, privacy or delivery coverage.

A retro music-player monitor is one replaceable, allowlisted display preset,
not a fixed-purpose screen or permission to embed arbitrary pages. Its playlist
and now-playing highlight must follow the actual audio clock. A moving level
display needs real audio measurements; otherwise show a static EQ or an honest
unavailable state. Keep motion/brightness restrained and preserve Hans credit.
Christmas music should use recognisable tunes with soft old-school synths.
Verify composition as well as recording rights: making a new synth cover does
not make a protected melody public domain. Keep pending songs out of live
selection until rights and the existing listening/delivery gates are satisfied.

## Begin with one lamp

Use a stable background plus a small number of state-dependent visual layers.
For a lamp, include its lit/unlit appearance and the light falling on the wall,
shade and nearby furniture. A glowing bulb alone often looks disconnected from
the room. Two pre-rendered off/on layers are sufficient for the first prototype;
brightness, colour and transitions can follow after the basic mapping works.

Composite the background and selected layers into frames before encoding for
YouTube. The existing pre-rendered packet-copy loop cannot independently change
a lamp baked into its pixels. Continuous compositing/encoding adds runtime work;
measure that workload rather than reusing the packet-copy CPU figure. Full 3D
rendering is optional, not required for one state-dependent light.

For spherical video, render matching off/on panoramas from the exact same camera,
projection, exposure and geometry. Blend with a seam-aware mask covering the
fixture and its light spill. Treat wraparound at longitude boundaries and poles
correctly. Viewer look-around is rotation from the capture point, not walking
through the room. One composited broadcast has one shared device state for all
viewers; it does not give each viewer an independent interactive scene.

## Home Assistant is the state source

First discover the existing supported HA API/credential route read-only. Consult
the host's optional Home Assistant access reference, rather than installing a
second integration or enabling a global MCP. Do not copy private host references,
tokens, household inventories or device identifiers into public skills/source.
Use the approved single-item secret resolver; never inline a token or bulk-read
the vault. Loading guidance is not permission to change network access.

An Alexa phrase may invoke an HA scene which controls several lights/switches.
Find that scene's member entities, then identify the specific physical fixture
to depict. HA scene state may be a last-activation timestamp, not on/off state.
Follow the member light/switch's reported state instead. Confirm the physical
mapping with the user; a friendly name alone does not establish which lamp is
visible in their room. Keep entity_id and a scene's member list as separate
fields in diagnostic output; attributes.entity_id must not overwrite the
scene's own identifier.

Treat source discovery and binding confirmation separately. A named weather,
climate or printer candidate is not automatically a confirmed binding. If the
publisher requires explicit confirmation, ask about the small related set and
retain the actual selection privately before setting its confirmed flag. A
configuration choice under existing signed coverage does not grant physical
control or expand that coverage. Leave ambiguous fixtures unbound/unknown.
Revalidate the complete resulting set of templates on the running HA server;
block/template acceptance is still not installation or actual MQTT delivery.

For initial observation, request only the necessary entity states/fields. If a
name search requires an entity catalogue, filter locally and return only relevant
light/group/scene matches, not a household inventory or unrelated Alexa switches.
Do not invoke scenes or services to discover what they do.

## Follow state, not commands

1. Establish an authenticated event subscription, take an initial snapshot and
   reconcile any events arriving during it so a change is not missed at startup.
2. Accept only the configured entity and supported fields. Use state_changed
   events rather than repeated agent/API polling. A long-lived application
   connection is not a request for an autonomous agent watcher.
3. Keep on, off, unknown and unavailable distinct. Show disconnected/stale state
   honestly; never silently treat an unavailable device as off. HA-reported state
   is not independent physical observation and can itself be optimistic or stale.
4. On reconnect, resynchronise current state before presenting it as fresh.
   Bound network timeouts, event input and retry behaviour in the implementation.
5. Apply state to a small validated render model, not executable scene commands.
   Keep freshness/connection metadata separate from visual brightness/colour.

To qualify MQTT recovery, use a finite read-only test client on the exact
approved topics. Receive the real records, interrupt only that client's socket,
and observe the actual disconnect, automatic reconnect, subscription acceptance
and retained/current deliveries. Do not synthesize callbacks or manually
reconnect while claiming automatic recovery. Check that disconnect clears the
visible snapshot and that original source timestamps survive recovery without
regression or locally invented freshness. A recovered retained colour may
already be expired; report it as stale rather than forcing the test to show all
records fresh. Unknown/unavailable device values remain distinct from transport
failure. Emit a passing verdict only after closing the client and confirming
its network thread stopped: JSON printed before a cleanup exception is not a
successful completed test. This proves that client path, not physical state
transitions, per-topic changes, long-run expiry or renderer/YouTube acceptance.

Start read-only: the digital room follows the home. Viewer-to-home control,
service calls, new users/tokens, HA configuration, credential delivery and firewall
changes are separate work requiring explicit scope and applicable approval. A
read-only client flag does not make an otherwise powerful token least-privilege.
Verify actual server-side permissions and keep credentials confined locally.
Public video should reveal only the agreed light state, not household activity,
occupancy or other sensors. Consider that even lamp state can disclose presence.

For a stopped unprivileged guest, stage only the signed exact-topic ACL and
preserve the actual mapped owner/group/mode; do not assume files are host-root
owned. Verify the original configuration digest, back up the exact ACL and
unmount after the bounded operation. Saved permissions are not broker proof:
test allowed writes/reads and prohibited writes/delivery on the actual broker
before production publication. A successful wildcard SUBACK alone does not
prove unauthorized messages can be received; some brokers filter delivery.

Plan actual broker connection slots before live ACL tests. Two test clients
in addition to an HA bridge, sender and web relay can exceed a four-client
limit and fail at TLS rather than MQTT authorization. Keep the approved limit;
when covered, briefly pause only an optional relay and include its restoration
in the independent rollback. Do not disturb a healthy sender or fabricate a
permission verdict from that transport failure. To prove outside-topic reader
denial, require an accepted nonretained synthetic seed, positive controls on
the same reader before/after it, and no outside-topic delivery in a bounded
window. Restore and verify the original ACL before production publication.
Then prove the restored relay's real signed delivery, not only active status.

Before a pinned-address listener starts, verify the guest's actual interface
address and route, not only a settled init process or a running container.
DHCP can assign a different address after a reboot. An address-bind failure
requires lease/address diagnosis, not repeated service starts or silently moving
TLS/consumer bindings. Prefer an explicit DHCP reservation and supported client
renewal where appropriate. Router changes, static addressing and extra boots
need their own applicable coverage; an unused address probe is not a reservation.

If the user instead reserves the observed address, obtain exact repair coverage
for the listener, client bindings and certificate identity together. Check CA as
well as leaf expiry against the runtime cutoff. Same-key renewal still changes
public trust-file bytes; keep it project-local, validate key continuity and
retain hostname checks. Inspect the actual firewall before proposing an edit:
a source-and-port rule may already cover the new guest address. Do not invent a
destination replacement when none exists. After startup, validate real socket/
TLS readiness rather than equating a Type=simple active state with readiness.
Retain a safe phase/error receipt before rollback; without it, a subsequent
successful correction does not prove the original failure's exact cause.

For multi-channel HA publication, avoid restart-on-every-event batches that can
starve later records. Bound pending work and render values at action execution,
not from old trigger snapshots. Recheck the fixed stop condition before each
send, including queued runs; an admission-time check alone is not enough. Keep
the wire freshness contract separate from the workload's shutdown boundary.
Reject boolean numeric attributes explicitly, even if a template number helper
would coerce them into elevation, temperature or progress.

When a working permanent lamp uses an accepted legacy wire schema, keep one
publisher responsible for that exact topic. A separately identified components
publisher may omit it while publishing the other channels; validate the real
payloads and retain unknowns for unconfirmed bindings. Existing broker ACLs do
not prove the native HA bridge forwards those topics. Inspect its exact topic
filters before installation. If adopting them needs a shared MQTT add-on restart,
check that operation's explicit coverage and disruption risk; a prior restart
grant for certificate trust alone is not blanket permission for another restart.
Check the actual accepted legacy timestamp format: a permanent publisher may
send UTC as `+00:00` rather than `Z`. Normalize those exact UTC forms in the room
adapter without changing the existing publisher or accepting arbitrary offsets.
When inspecting native HA MQTT, use the actual Supervisor-reported application
identity; container naming can use `app_` rather than older `addon_` names.
Never emit full add-on options: reduce to explicit non-secret fields on HA.

Use the running HA server's supported validation API for triggers, conditions
and actions, plus bounded actual template renders. Importing its schema in a
standalone Python process can fail the registered-event-loop guard even inside
an ordinary asyncio loop; diagnose that harness failure rather than disabling
the guard or declaring the candidate invalid. Block/template validation is not
a complete top-level configuration check, installation, actual MQTT delivery or
queue/latency acceptance. Keep those deployment gates explicit.

## Acceptance before expanding

For permanent observation, separate the HA/MQTT backend, optional web access
lease and video sender lifecycles. Inspect the entire path for trial cutoffs:
automation conditions, service RuntimeMaxSec, container shutdown and CA/leaf
expiry can each independently break it. Replacing these controls requires an
explicit reviewed posture decision and valid scope; permanent application
behaviour is not permanent agent authority. Preserve freshness, unknown states,
exact-topic ACLs, source restrictions, resource caps and manual sender startup.
Certificate renewal must have reviewed key custody and fixed server identity;
do not disable TLS checks or introduce an arbitrary signing endpoint. Test a
wrong-key CSR and requested unrelated SAN. Reload certificates when supported:
stopping a broker can propagate through a running encoder's Requires dependency.
Prove actual fresh HA-to-receiver delivery and encoded state separately from
boot wiring, browser-buffered playback and YouTube broadcast acceptance.

Use controlled synthetic on/off/unavailable inputs first; test the masks and
state transitions without household credentials. Then validate an authorised
real device transition with the user: HA state, rendered change, encoded output
and actual viewer playback. Do not automatically switch a physical light as a
test. Measure renderer/encoder resource use and end-to-end delay; local response
and YouTube audience latency differ. Preserve visible Hans credit and GPLv3+.
Do not call a static loop a live-state digital twin before this path works.

## Whole-room browser integration

Keep preview state and observed state separate. Start every live channel as
unknown; do not inherit URL demonstration settings. Transport freshness must
remove stale progress, temperature and colour as well as state. Label manual
helpers as manual, not sensed presence. Disable model state controls in the
observation page; camera and local audio controls can remain available.

Test a fresh isolated real browser as well as Node fixtures. Browser-native
timer functions called through an arbitrary object may reject the receiver;
wrap `setTimeout`/`clearTimeout` in functions instead of storing bare methods.
Exercise initialization, independent transitions, unknown/unavailable modes,
disconnect and disposal. A local synthetic browser pass does not prove actual
broker permissions, live source mapping or deployed video behaviour.

When the room uses the full observation feed, apply its one validated
CheerLights colour to shelf, tree and collar; do not leave a separate browser
fetch active that could hide a broken MQTT path. Unknown colour extinguishes
emission, not a fabricated live colour. A successful subscriber is not a
completed printer, weather or heating visualization.

When adapting the cached public colour feed to MQTT, preserve its successful
observation timestamp and fixed expiry. A cached read must not renew freshness;
an unchanged colour can refresh only after a new successful fetch. Coalesce
concurrent demand, retry failed broker acceptance without marking it delivered,
reject older or conflicting equal-time records, and recheck expiry/deadline
immediately before sending. A tested adapter with an injected writer is not a
connected publisher: qualify its actual application execution path, credential
boundary and broker delivery before claiming the CheerLights integration works.

Use finite original monitor presets instead of captured screens or URL-driven
content. Separate a manually selected printing display from actual printer
state. Give each printer its own state/progress/head animation; invalid or stale
progress must remove the progress bar and growing object. Unknown is not idle.
Place printed objects inside the printer shell and test door occlusion. Animate
heat only from active heating demand, never merely a temperature or heat mode.
Keep temperature units explicit. Window weather can be stylised, but missing
or unsupported source conditions must not become invented rain. Qualify these
same features in the actual spherical video compositor; browser visuals alone
do not prove a full-room broadcast or its performance.

For offline sparse spherical layers, keep nonselected geometry as depth-only
occluders and restore every original material afterward. Include every rendered
primitive, not only meshes: carpet points can otherwise leak into an object
export. Bake light shadows with original materials before depth-only export.
Check an absent-object export is fully transparent and a repeat full capture is
unchanged. Compare actual opaque layer pixels with the full spherical reference.
Normal offscreen targets may bypass display tone mapping; match the display's
ACES/sRGB path explicitly and export straight alpha without black fringes.
These checks do not qualify partial-alpha reconstruction, animated shadows or
combined light spill. A synthetic compositor CPU measurement without encoding
is not actual guest qualification or proof of a sustainable full-room stream.

Reconstruct an actual full frame from the background and exported object before
qualifying an atlas. Opaque pixels can match while partial edges are badly wrong.
Combine premultiplied scene-linear light before tone mapping; blending already
display-mapped dark fur against a bright HDR background can produce severe dark
edges. Keep the CPU ACES/sRGB transform aligned with the pinned GPU shader and
retain the shader's third-party notices when adapting its math. Translucent
foregrounds must attenuate coverage, not act like opaque depth-only objects.
Separately filtered/projected cube layers can still disagree at partial edges;
check production resolution and projection ordering rather than calling a
linear-light implementation complete from unit tests. Do not waive remaining
shadow, occlusion, lighting-interaction or actual guest/encoder gates.

If separate alpha exports fail because projected coverage and shadows interact,
use signed scene-linear differences of complete with/without cohort renders.
Keep negative radiance differences, bind them to an exact background digest and
split a jointly rendered cohort into disjoint tiles. Never assume independently
exported overlapping differences are additive. Reconstruct every exported phase
against its actual full-scene reference, then test combined compositing and
real encoding. Four2Hz samples encoded at20fps do not prove smooth20Hz motion,
all lighting/state combinations or live acceptance. Keep diagnostic fixture
manifests out of a production loader. Process RSS high-water marks are not an
aggregate memory measurement; qualify the actual constrained sender cgroup.

Do not silently retain old bulb albedo when CheerLights becomes unknown: an
unlit neutral material makes missing state deterministic and avoids displaying
the previous live colour as current. Test recovery as well as darkening.
For twinkling bulbs, propagate the shared colour to every cloned bulb material,
not only its control material. Animate brightness relative to the validated
base intensity so missing/stale input cannot relight the tree. Test the actual
tree, shelf and pet-collar targets together, including neutral albedo on expiry.

Avoid enumerating every possible RGB, temperature and progress value into an
exact-state atlas. Qualify parameterized visuals against full-scene references.
Inspect the actual asset-context key early: if it retains temperature, printer
progress, monitor preset and independent room modes, finishing one full captured
cycle does not cover their combinations. Flag that delivery limitation before
generating more fixed configurations. Ask Alex before changing rendering hosts
or live topology; a selected GPU test is not authority for a new live host.
An existing approved GPU can be tested offline with synthetic full-room state,
the actual spherical camera, and a GPU-completion barrier. Separate drawing
from image readback, transport and encoding. Record actual draw calls and owned
browser-process CPU deltas when reduced resolution does not improve measured
throughput; do not infer a pixel bottleneck or a successful stream from render
timings alone. Preserve source/quality profiles and compare images before
adopting a sampling change. Keep screenshots/exports and their restoration
separate from render-only timing, and retain failed cases and actual corrections.
For measured draw overhead, batch only repeated static geometry with shared
materials under the same parent. Preserve the existing factory's geometry,
scale, shadow flags and material identity; leave animated references and hinges
independent. Count instances as logical objects in geometry tests, not as removed
detail. Compare full-scene captures at changed lighting/motion contexts. Report
raw half-float differences separately from display-pixel differences, and retain
their actual locations/magnitudes; a sampled display match is not exact radiance
identity, full-cycle qualification or a sustainable streaming result.
Check whether spherical capture redraws identical world-space shadow maps for
all six cube views. With unchanged geometry/lights during a frame, explicitly
invalidate once after state/animation updates, then reuse the map across faces.
Initialise the shadow textures during startup too: skipping the initial update
can make the first observed frame differ from its repeat. Test initial/repeated
frames, return-to-state after other poses, and separate full-frame references.
Fewer draw calls do not prove20fps or qualify image readback/encoding. Cross-frame
reuse additionally needs invalidation for moving casters, visibility and light
changes; unchanged lamp state alone does not establish an unchanged shadow map.
For this fixed offline room source, a conservative cross-frame shadow key can
bind every effective record value/progress/unit and the actual held wardrobe
hinges, omitting wire timestamps. Bind animation time whenever pets, cars,
printing or potentially moving effects are active. Commit the key only after
successful drawing; force original-material shadow updates for layer exports.
Freshness must be resolved before computing the key so expiry cannot preserve
an old observation. Tree emissive twinkle still needs colour rendering even
when its shadow geometry is unchanged. Prove actual skipped shadow draw calls
and redraw after a light/motion change, as well as full-frame comparisons.
Keep cold shader/geometry startup costs separate from warm unchanged frames;
fast static drawing does not qualify continuously moving pets or image export.
Measure pixel export separately: full1080p linear RGBA half-floats are16,588,800
bytes/frame, and browser conversion/base64/CDP replies can dominate a fast draw.
For an already authorised offline GPU test, query the existing browser's
WebCodecs capabilities without new flags/drivers or camera/microphone access.
If testing direct canvas-to-H264, retain the requested software/hardware
preference honestly, close each VideoFrame/encoder, bound queued surfaces and
the existing reply size, and validate actual decoded dimensions/frame count.
Nominal20fps timestamps do not prove20fps throughput. Separate cold shader
startup, drawing, canvas-frame conversion and encoding/backpressure. A decoded
video-only clip is not audio, paced delivery, spherical-player or live-host
qualification; a new live rendering host still needs its own signed coverage.
For warm codec trials, flush the explicit warmup prefix before starting its
measurement while retaining the same encoder. Keep cold costs and every frame
in the artifact. Count submitted-but-not-output frames for a surface bound;
codec admission-queue length alone is not that count. Event-driven release-one
backpressure may still be slower than bounded flush batches: compare actual
throughput/bytes and retain the baseline when the trial does not improve it.
Check a named older export before attributing timing variation to the candidate;
presence proves possible contention, not its causal contribution. Preserve saved
work and obtain an unresolved priority decision before interrupting that export.
Linear-light lamp contributions can be additive at a fixed geometry/colour;
RGB material albedo sharing a light colour can introduce quadratic terms, and
changing both lamps and RGB can introduce cross terms. A single-pose basis or
three held-out colours does not establish all moving/combined states. Keep
reference output-transform differences separate from composition errors.

For slow finite exports, checkpoint exact completed frames with checksums,
complete fixture context, phase, dimensions and served-source digest. Resume
only matching verified outputs under a fresh bounded job. Write completion
atomically and reject incomplete manifests for qualification. Do not rerun
already-proved motion merely because a later lighting batch hit its deadline.

When a frozen bundle is still used by a baseline, build current source into
separate owned bytes and pass that candidate explicitly through offline
capture, packing and qualification. Verify actual saved bundle bytes against
each capture's SHA256; accepting a claimed digest is not source verification.
Keep the default frozen-source check and negative changed-source tests. Do not
overwrite the baseline or remove a source guard to make a new capture pass.
A reporting-wrapper failure after an authoritative receipt was written calls
for reading that receipt, not rerunning the successful capture/diagnostic.

Check whether an existing authorised offline graphics backend is available
before assuming software rendering is the only route. Record the actual WebGL
backend; preserve sandbox/device boundaries and fail a requested hardware mode
if it silently falls back. This does not authorise GPU/driver/browser changes
in a constrained streaming guest. Large framed export pipes must scan incoming
bytes once, not repeatedly flatten/scan a growing reply. Preserve response byte
bounds, split-UTF8/multiple-message handling and fail-closed error paths.

For bounded animation assets, give moving features a common seamless period
without resetting independent counters or quantizing browser motion. Test their
poses at several phases plus one period, then compare actual complete spherical
loop endpoints. Identical endpoints do not prove all intermediate20fps frames,
smooth encoded playback, state transitions or actual guest resource acceptance.

For small pet gestures, use smooth deterministic pulses within that period.
Keep the rug/world anchor fixed, reset body/head/paw offsets when presence is
absent or unknown, and test the actual geometry's floor clearance through the
gesture. Settling, stretching, blinking and tail movement are artwork enabled
by manual presence helpers, not sensed behaviour. Preserve inherited collar
transforms and the same validated CheerLights colour/expiry behaviour.

For compressed joint radiance cycles, decode only the requested phase and retain
one frame cache. Derive decompressed size from disjoint aligned grid tiles, then
limit zlib output to that size plus one detection byte. Reject incomplete,
trailing or concatenated streams, changed digests and nonfinite pixels. Back
NumPy views with immutable bytes, bind every patch to its exact background,
and release the old cache before replacing it. A caller retaining old views
owns those extra allocations. Asset byte limits are not whole-sender memory
proof. Finalize only complete source-bound captures; compare every restored
frame's full-scene hash with its capture receipt before actual encode/decode.
Keep fixture rejection enabled by default even after local tests pass.

When porting measured monitor filtering, preserve its own colour conversion;
the mip storage's `1/2.4` exponent and ties-to-even byte rounding differ from the
room display's `.41666` conversion. Preserve float32/float64 storage, the ordered
four-texel reduction and measured bilinear/LOD weights. A native quantizer can
use exact byte-transition thresholds derived from the unchanged reference, not
an approximate gamma curve. Test boundary neighbours, signed zero, mixed
precision, immutable retained output and malformed input. Qualify float32
thresholds with the finite check-monitor-mip-quantizer.py exhaustive mode; keep
float64 boundary/sample evidence distinct from exhaustive-domain proof. Compare
real saved artwork through mip filtering, response, projection and final display,
not only flat textures. Parent source/context/freshness admission and child
cleanup remain required. Separate diagnostic children and local equality do not
prove a sustainable complete container pipeline or current-scene support.

Separate offline reference-hash qualification from the measured live-style
compositor/encoder pass. Otherwise hashing full restored frames can overstate
the CPU required by the actual sender. Linux `getrusage` high-water marks may
include launcher history across exec; compare them with `/proc/PID/status`
VmHWM/VmRSS before diagnosing a memory failure. Per-process peaks and sampled
RSS sums still do not replace the actual constrained sender cgroup test.

Test ordinary lamps and live RGB together before using a factorized lighting
model. Fixed geometry can need background, lamp, linear RGB, quadratic RGB and
lamp-times-RGB terms; separately passing lamp and RGB tests does not establish
their combination. Unknown RGB has neutral unlit material, so keep its own
background/lamp basis instead of treating it as active black. Compare held-out
combined states with actual full-scene captures at different poses/contexts and
report negative predicted light before any diagnostic display clipping. Frozen
capture strips with their own digests let a bounded-memory checker verify the
exact bytes decoded. A few matching poses are not a full animated parameterized
runtime, arbitrary state-transition or actual guest acceptance proof.

Profile a real parameter transition before choosing a codec or changing the
runtime. A decoder with a fast reputation may not help when its wrapper allocates
and copies large buffers repeatedly. If an already-authorized authenticated OS
codec is suitable, check the exact native ABI, input/output lengths, malformed
blocks, trailing data and resource bounds. Do not silently install another
dependency or expand service privileges. Private reusable decode workspaces can
avoid repeated allocations, but their transient views must never escape as
immutable cached assets; return independently owned immutable display frames.
Keep failed codec trials separate from the corrected workload's evidence.

Bind a fixed-pose response to its exact non-light geometry, source and phase;
ignore only the parameters that the response actually supports. Report it as a
component, not a moving scene. Measure whole parameter rebuilds and actual encode
CPU, not just unchanged-cache throughput. A transition can exceed the frame
budget even when average CPU fits. Prepare new display state off the writer path,
preserve latest-state ordering and stale/unknown handling, and retain the actual
lag guard and constrained guest acceptance gates.

An off-writer preparer should have one in-flight job and one replaceable pending
request, not a growing queue. Publish only if the completed revision is still
desired and fresh. Same-state acknowledgements can refresh their validated
freshness without endlessly cancelling preparation; a genuinely expired request
needs a new revision on recovery. Keep expired images invalid and preparation
errors visible to the writer. Test these cases with events rather than sleep-
based races. Application worker threads are not autonomous agent monitoring.

Prepared monitor artwork also belongs off the frame writer: PNG reads, hashes
and decoding can block even when lighting is already prepared. Key the worker
from actual produced-PCM metadata and validated colour, not another audio clock.
Keep one in-flight/latest pending request and publish detached immutable pixels.
Distinguish omitted startup metadata from explicitly invalid/missing playback;
the latter must cancel older artwork. Recheck lighting and artwork generations
after composition, and retain provider ownership if worker shutdown times out.
Prove no writer wait with a blocked reader, then revalidate actual complete-room
references. Fixed diagnostic artwork does not qualify audio-clock synchronization,
all motion phases, paced encoding or live acceptance.

When moving that player into the native graph, transfer the admitted monitor
region and artwork together. Keep the fixture/source/geometry/wardrobe/backend
and exact camera checks; a separately proved printing/music diagnostic bridge
is not permission to alias the graph's contexts. The offline lighting_player
descriptor binds the monitor and artwork manifests by digest and excludes the
older player descriptor. Context catalogs must still advertise that produced
PCM is required, rather than silently dropping the audio-clock adapter.
Start its workers with the graph, not while merely loading the parts. Join ALL
monitor workers before closing any graph-owned provider or native pipe; timeout
retains ownership for explicit cleanup. Test a partial startup failure and an
OS thread-launch failure as well as ordinary stop. Account for monitor arrays,
working generations and image buffers in the existing admission estimate, while
keeping actual cgroup measurement and paced acceptance separate. Startup priming
may wait within one deadline; the normal frame path must never wait.

A qualification digest in a manifest is not evidence that the loader checked
the qualification. Read and hash the actual saved report before native startup;
require its exact source and ordered held-out cases, passing cube/display errors,
zero excessive-error channels and native/reference agreement. Refuse missing,
changed or unsafe files and rehashed failed/incomplete/reordered reports. Share
this validation with offline report packaging so their acceptance cannot drift.
Saved-report validation is not a new numerical comparison or permission to
extend the admitted animation phases; preserve those independent guards.

Check graph admission before attempting a real-room integration diagnostic:
the motion loader may accept an explicitly partial fixture while the complete
MotionFrameRenderer still requires all320 ordered phases. A matching one-pose
room/monitor reference fixes a context mismatch, not that cycle requirement.
Retain the refusal and the unsupported-phase guards; do not label repeated poses
as a complete animation or use a stubbed base to claim actual graph acceptance.
Before proposing a printing/music context bridge, compare matching independently
saved full-scene references. Require only that exact preset to differ; retain
source/backend/camera/phase and every other state value. Check linear changes
as well as displayed pixels outside the replacement region, hash actual decoded
strips, pin capture headers through the comparison and recheck source bytes.
A localized difference at one pose supports a candidate bridge, not permission
to alias contexts or remove complete-cycle monitor/graph guards.
After a workstation reboot, reconcile the exact prior owner and saved prefix,
preserve a stale lock, and validate source/backend bindings before resuming the
original capture. Missing temporary binaries can be rebuilt and hash-compared;
neither a missing session handle nor saved files prove graceful termination.

Test actual pacing with the real encoder preset/thread count and original audio,
not only an ultrafast video-only benchmark. A finite single-CPU local test can
expose contention but does not replace the target cgroup. Count frames AND prove
that each requested state actually reached encoding; a full frame count can hide
old-state repetition. Retain failure metrics before acceptance assertions. Use
decoded-frame comparisons to investigate missing states, and preserve ambiguous
comparisons as ambiguous. Do not relax the lag guard or slow inputs to hide a
failure. If threading alone fails, reduce decoded/processed data per update.

For incremental lighting, store independently bounded, hashed coefficient blocks
and decode only changed terms. Choose a stateless rebuild if it touches fewer
terms. Accumulate in adequate precision and compare repeated reversals with an
independent stateless reference. Commit only after the entire candidate validates;
a corrupt later block must not poison previously committed state. Negative light
requires diagnosis/rebuild, not hidden clipping. This optimization does not make
a fixed-pose response suitable for moving geometry.

To extend lighting responses to motion, first compare adjacent phases with the
entire non-time context and renderer backend fixed. Retain every nonzero signed
coefficient change, including very small changes and altered shadows. Losslessly
round-trip cropped blocks and compare reconstructed coefficients and held-out
full-scene renders. A two-phase sparse result can justify implementing a moving
loader; it proves neither a complete cycle nor its real-time encoding cost.

Bind sparse motion to the exact reference coefficients, not only their source
and state identifiers. Keep each phase an absolute correction to that reference
rather than a chain of deltas, so skipped/out-of-order frames cannot accumulate
drift. Bound and hash phase metadata/payloads, reject missing phases instead of
choosing a nearby image, and keep partial cycles explicitly fixture-only.
Profile the actual paced pipeline: even sparse coefficient payloads can be slow
if the display transform remaps full bands of unchanged pixels. Mapping only
exactly changed pixels can avoid that work without a threshold or approximation.
Recheck raw-reference pixels and actual encoding after such a correction. A
single-owner motion renderer cannot safely share mutable reference lighting
with an off-writer worker; integrate prepared snapshots and newest-state ordering
before claiming simultaneous motion and lamp-change acceptance.

A zero-copy hand-off needs strict ownership: freeze each committed accumulator,
export a read-only buffer, and never reuse it for later arithmetic. Prepare the
next candidate separately; keep the snapshot paired with its exact display frame,
weights and source/context identity. Account for a writer retaining one older
generation. This is a trusted-module ownership contract, not arbitrary-code
isolation. Test the actual overlap with events: let the worker commit new state
while the writer still renders the previously published snapshot. Check source
expiry again after composition, not just before it. Preserve both pass and fail
trials when performance varies; a near-one-CPU result has little headroom and
does not qualify an entire motion cycle or the actual constrained guest.

For large motion packs, checkpoint the exact source/reference/ordered phase plan
and hashes of completed metadata and payloads. Resume only that plan, verify
saved outputs and never overwrite a conflicting or finalized bundle. Commit
phase outputs before recording them complete; orphaned partial files are not
completion. Stream large hashes within file-size bounds rather than allocating
whole payloads. Discover phase metadata cheaply, but still verify every decoded
source strip during compilation and keep full-reference verification separate.
Test a controlled pause/resume against byte-identical uninterrupted output;
label it accurately rather than claiming signal-kill recovery.

A cycle catalogue must bind scene, design and graphics backend and distinguish
captured phases from pixel qualification and live completion. Require every
planned20Hz phase before declaring capture complete; reuse exact completed seeds
and allow only one incomplete phase in flight. If a capture checkpoint advances
before its enclosing index, recover only after its old header and frame prefix
reproduce the saved checksum, then verify the frame data. Keep metadata reads
bounded/no-follow and use exclusive temporary files for checkpoint replacement.
After an unexpected signal exit, reconcile saved state and the exact isolated
browser workload before retrying. Preserved files do not establish graceful
termination or explain the signal's origin; retain that uncertainty.

Handle SIGINT/SIGTERM with an explicit cancellation signal shared by the runner
and capture session. Stop only the browser process group created by that session,
finish cleanup before recording a successful interruption receipt, and preserve
the original signal exit status. Check already-cancelled work before launch and
stop scheduling further phases after cancellation. Test actual in-flight abort
and controlled signals separately from ordinary checkpoint resume. A Node-owned
timeout cannot guarantee cleanup after SIGKILL or a blocked event loop; do not
claim that coverage from graceful cancellation tests.

Large reference qualification also needs bounded resume, not just capture and
packing. Bind its plan to exact asset manifests, ordered capture digests and
checker/compositor implementation. Publish immutable phase receipts atomically
without overwriting conflicts; resume only an exact completed prefix containing
every expected held-out case. Yield between phases before the workload timeout.
Reject failed pixel comparisons, changed plans and malformed/symlink receipts;
retain failure evidence rather than treating reported metrics as acceptance.
Test a controlled pause/resume against actual references and prove completed
phases were skipped. Label clock-controlled yields separately from signal-kill
recovery; neither reference completion nor a resumable checker proves paced
encoding, an entire motion cycle, actual guest limits or live playback.

While a capture/pack is still growing, a separate immutable prefix manifest can
qualify saved motion numerically without pretending the final cycle exists.
Keep it explicitly synthetic/incomplete and distinct from motion.json; validate
every committed phase/payload/capture binding before snapshotting. The complete
graph's320-phase admission stays unchanged. A finite application job may perform
the remaining exact reference work in bounded batches, verifying its grant for
each batch and stopping on failure or no progress. Confirm a newly committed
comparison at startup, not merely a launched wrapper. Do not use agent polling
to drive that computation or transfer receipts to a larger plan without matching
source, reference, implementation and every reused phase identity.

For a growing exact motion prefix, reuse-room-motion-references.py can transfer
already verified phase comparisons into a new larger fixed plan. It requires
unchanged canonical source/context/phase descriptors, capture/case identities,
actual checker/native/source/reference bytes, and rehashed reference/phase
payload blocks. Transfer only the prior validator's completed prefix, preserve
the old proof, and retain explicit reuse provenance in the new destination.
Reused comparisons are not newly rendered comparisons; unchecked phases remain
unchecked. Exercise both corrupted same-length payloads and a real source-bound
reuse before relying on this path. This does not relax cycle or graph admission.
If the progress writer serializes the plan differently, verify the provenance
hash against the original source-plan bytes and compare the parsed source and
progress plans for equality. Do not compare one file's byte digest with another
serialization or discard the byte binding to make that check pass.

A finalized motion bundle is immutable, not another resumable packing prefix.
At the final handoff, read its actual motion.json and require exact equality
with the complete recovered phase plan; do not call a resume operation that
correctly refuses finalized output. Transfer only fully verified prefix receipts
and compare the remaining phases against their real references. Complete
numerical qualification still needs a separate actual graph handoff, paced
writer/audio and constrained-guest test; none implies the others passed.

Before a long monitor capture, account for the actual raw evidence volume.
room-monitor-capture-archive.py can retain lossless zstd per-file patches against
one exact baseline and restore a new capture directory. Preserve that baseline;
patches are not standalone captures. Verify original, baseline, encoded and
restored hashes, complete asset layout, decoder size/time bounds and actual
consumer compatibility before relying on recovery. Archive completion is not
pixel qualification. Never delete existing raw captures merely because a sample
compressed well; any temporary-capture cleanup needs exact ownership and verified
recoverability. Keep full-cycle capture, qualification and runtime admission
separate, and do not infer a whole-cycle compression ratio from one phase.

A long monitor-capture application also needs cooperative cancellation. Forward
SIGINT/SIGTERM through the exporter to its existing isolated capture signal,
await its owned browser cleanup, retain committed cases and preserve the signal
exit status. An interrupted final phase is complete, not resumable: inspect the
final manifest as well as the partial journal. Test a real stop after committed
work, verify the exact owned browser is gone, then resume that source-bound
checkpoint and qualify its completed output. Do not equate graceful cancellation
with SIGKILL recovery or use a wrapper exit alone as browser-cleanup evidence.

When compiling alongside a finite capture, an explicit appendable mode may grow
only an unfinished contiguous phase prefix. Retain the exact source/reference,
anchor and every previously planned capture digest; recheck all committed
metadata and payload bytes before updating the plan. Reject gaps, reordering,
changed earlier captures and finalized bundles. Preserve fixed-plan behaviour
by default. A fully compiled prefix is still incomplete: publish the final cycle
only after all320 ordered20Hz phases exist. This changes neither fixture-only
admission nor pixel/runtime qualification, and does not authorize another raw
capture, collector restart, polling loop or live cutover.

A paced full-cycle trial must select every exact ordered phase, not alternate
two known poses for the same frame count. Require complete current-source-bound
reference receipts before the timed full-cycle pass; do not spend that pacing
window redoing offline reference checks. Reject partial, reordered or duplicate
phase plans and record the actual phases written. Keep failed runtime metrics
separate from decoded completion, preserve the encoder and lag guard, and keep
guest-resource, state-transition and viewer/listener acceptance gates explicit.

Check original audio packet order as well as membership and nonzero decoding.
AAC priming/skip-sample metadata can make FFmpeg omit an initial negative-PTS
packet on subsequent loops. Record the exact difference; do not silently relabel
packet membership as an exact cyclic loop or as listening/seam acceptance.

A lossless repack can reduce disk/page-cache pressure without lowering scene
quality. First measure representative real blocks using an already approved OS
codec, with explicit native ABI/length bounds and exact decoded-byte comparison.
Keep the original if a candidate block is not smaller. Repack every coefficient
term, including currently inactive lighting terms; do not narrow future states.
Preserve the original pack and write a separate complete source-bound manifest
only after all phases validate. Compare actual rendered cycles too. A large
compressed-size or decode-only saving may yield a small whole-compositor saving;
do not extrapolate it to encoding or guest acceptance. Changed manifests need
their own applicable qualification; never edit old reference receipts to fit.

Unknown/unavailable lamp artwork is separate from the on/off light basis. If the
model displays a status label, do not silently render an observed-off lamp for
unknown state. Compare exact-context off/unknown/unavailable captures, validate
that only the selected status changed, and check both signed-patch reconstruction
and label removal. Inspect the actual projected text. A single-pose/light-setting
proof does not establish independence from lighting, animated occlusion or other
room contexts; retain unsupported-state refusal until that coverage is qualified.
Even an unlit, fixed-position sprite can have a background-dependent signed
delta through projection/edge coverage. Compare the actual deltas under changed
lighting and motion before reusing one. Keep negative predictions as a failed
case; do not clip them to manufacture a display comparison. An exact patch for
each sampled context is not a generally reusable status renderer.
Separately projected premultiplied colour and alpha can still disagree with
joint scene projection at edges. Before attributing small differences to half-
float capture, compare actual float32 regions with the same full-scene reference.
Crop on the producer side to preserve the existing response-size boundary.
Keep original scene and instrumented export digests separate; verify a complete
unmodified scene capture when adding an export-only layer. Region comparisons
and identical sampled layers do not qualify full-frame or full-cycle rendering.
Distinguish readback precision from cube-target precision. A float32 spherical
region may still originate in a HalfFloat cube. Compare composition on actual
cube samples before projection, then project an untouched reference cube too.
If the untouched reference has the same error, diagnose the sampler separately
instead of changing an already exact composition step. A backend-specific filter
trial is not generally qualified interpolation or whole-context coverage.
If native analytic filtering differs from the original graphics backend, an
independent one-hot texel grid can measure its four interpolation weights. Bind
the resulting lookup to the exact source/camera/projection region and backend;
do not infer backend-independent behaviour or fit weights to room colours.
Validate the native composition/project/display path against separate actual
full-scene references. Matching sampled regions does not prove availability of
the current background, all phases/contexts or live sender performance.
For a status overlay's changing cube background, reuse the validated lighting
response model/loader with explicit region dimensions where supported. Keep the
pose and nonlighting context bound; do not silently reuse a frozen background
through animation. Prepare linear pixels off the writer path, then compose and
project before the display transform. Validate the entire native chain against
additional full-scene status references not used in fitting the response.

When adapting a region response to an existing motion loader, use that loader's
exact manifest contract rather than inventing a compatible-looking type name.
If admission fails after payload creation, preserve the failed manifest and
recover only its exact source/reference/phase plan; revalidate payloads, capture
provenance and held-out comparisons before accepting a corrected manifest.
Partial-pose success is not a complete cycle. Keep full-cycle pixel qualification
separate from paced encoding: a complete reference pass can still fail the
unchanged runtime lag guard. Retain the failed partial runtime metrics and fix
the measured work rather than relaxing that guard or quoting its CPU ratio as
a completed-cycle result.

When sparse motion is grouped in wide bands, profile the actual accumulation
and validation work as well as decoding. Limit the temporary accumulator to the
union rectangle of active blocks when the rest is an already validated immutable
reference. Preserve absolute coordinates, block order and every signed correction;
validate all changed radiance before committing. Pair old/new native comparisons
using process CPU as well as wall time when other offline jobs may contend for
the CPU. A sampled speedup and byte identity do not replace fresh complete-source
reference qualification, paced encoding or actual constrained guest acceptance.

For moving preprojection status backgrounds, retain scene-linear pixels through
the motion step; a display-mapped RGB frame cannot recover the needed radiance.
Reuse the native phase metadata/codec and committed reference snapshots, keep a
single writer and recheck selection expiry after composition. Bound any extra
full-region accumulator and output storage. Keep the region/backend sidecar
binding with its caller, and reject negative/nonfinite/HalfFloat-overflow results
rather than clipping. Compare both the moving background and the complete
label→projection→display chain with separate actual captures at multiple poses.
Two sampled poses do not establish the entire cycle or justify removing live
unknown-state guards.

When extending a status proof to a complete motion cycle, reuse an exact hashed
background qualification rather than repeating or copying every background case
into each status receipt. Keep the independently captured per-pose status pixels
and their native composition/projection comparison separately bound. Use an exact
20Hz index conversion, not truncation of floating-point seconds. Save each
verified pose under a single exclusive workload lock; resume only an unchanged
cleanly yielded prefix and reconcile unexpected failures before retry. Prove a
new capture/comparison at startup, not just reuse of a seed. A complete tall-lamp
status plan still does not qualify another fixture, room context or live sender.

For native status handoff, keep the full-frame renderer's production guard intact
until admission is qualified. A diagnostic wrapper may normalize an explicit fresh
unknown lamp to off only for its internal illumination basis, preserve the original
wire observation and return nothing until matching status artwork is composed.
Start full-frame and region preparations without blocking the writer; check both
current generations and expiry again after projection/output creation. Known
on/off must remove the overlay. Compare real room-frame output with independent
status pixels and unchanged pixels outside the region, not only mocked stages.
An extra frame copy and second preparer still need actual pacing/cgroup proof.

A finite paced cycle can finish under a lag guard while consuming more than one
CPU-second per video second on a one-CPU budget. Record that as finite completion,
not sustainable target-resource acceptance. Retain the exact lag and state-delivery
metrics, profile the actual parameter transitions, and correct measured work
before another paced trial. Do not widen resources or the guard to turn completion
into acceptance. A separate complete projected-status cycle does not extend a
sampled room-frame handoff or qualify another fixture/context.

When a real guest fails despite local pacing success, retain its failed frame
count and do not report CPU divided by the planned full duration as completed
throughput. Measure the actual cgroup, including encoder children and file cache,
plus swap/events and quota throttling. A finite event-driven diagnostic can time
composition and pipe writes and take before/after I/O, scheduler and pressure
counters without model polling. Keep its artifacts and unit separate from the
acceptance attempt. Pressure intervals overlap, and timing hooks affect workload;
do not sum overlapping delays or call an instrumented completion a performance
fix. Record explicit test CPU affinity separately from the service's CPU quota.

If coefficient accumulation is a measured hotspot, exact+1/-1 weights can use
float64-target add/subtract from finite float32 coefficients without allocating
a multiplied float64 block. Preserve term order, validation, transactional
commit and workspace ownership; keep the general double-precision path for
other weights. Compare original and candidate linear/display bytes on actual
transitions. A preparation-only saving is not a whole-pipeline speedup; refresh
dependent current-source qualification before deployment.

A newly allocated display frame can use the same trusted-module ownership
contract as a committed linear snapshot: make its owner read-only, export a
read-only view, and never reuse that storage. Prove ordinary writable-view
refusal and retain an old output across updates and failures. Compare actual
full-cycle pixels against the old bytes-copy handoff; interleave old/new frame
timings to reduce sequence bias. This is not arbitrary-code isolation, and a
native-frame saving does not establish paced encoder or cgroup acceptance.

Qualify the actual production writer, not only a similar encoder command. A
rawvideo-pipe diagnostic and a PyAV ndarray writer have different copies,
scheduling and codec setup. Import the unchanged actual writer into a finite
offline application with a prepared frame provider, original AAC and existing
encoder options/lag guard; keep credentials and network access absent. Verify
real encoded startup, every ordered phase, delivery of each requested lighting
generation and complete decoding under the actual guest cgroup. Record CPU
affinity differences explicitly instead of attributing a changed outcome to one
cause. A successful finite cycle does not qualify every scene context or the
HA-to-viewer path. Report whole-trial memory peaks as such when they include
asset loading and post-encode decoding; do not imply ample sustained headroom.

A renewed source checkout does not prove a deployed relay has the same cutoff.
Inspect the installed script and independent unit runtime before restarting.
Repair only values actually covered by the signed renewal, preserve backups and
permissions, and verify a fresh broker observation is accepted by the protected
web route and displayed by the authenticated viewer. A shorter unchanged unit
runtime can still end the feed before the website lease expires; report that
limit rather than silently relaxing it. Current-state display is not a physical
transition test. For encoder startup checks, allow normal output buffering:
one completed frame may not yet be flushed to disk. Prove several actual encode
iterations and output, retaining a failed fixture separately from its correction.

Qualify a new deployment entrypoint as well as an injected renderer fixture.
When adapting an older fixed-resolution baseline, resize every state exactly
once before encoding, reject mismatched source/output sizes and leave original
assets intact. Require explicit recovery cards instead of silently selecting a
legacy mode. Invoke the actual CLI with no credentials/network and inspect its
complete decoded output; fake-loader unit tests are complementary. Startup can
be observed with bounded file events and an actual encoded-video tag, not a
process flag or a container header. Preserve private URL redaction on failures.

Offline CLI qualification may skip imports used only by the live MQTT path.
Stage the complete transitive runtime module set in the root-owned deployment
directory; verify unchanged dependency hashes against the accepted baseline.
Before a corrected live launch, import the real entrypoint and subscriber as
the service identity without exposing credentials. A missing-module failure
is a packaging failure, not justification for broader privileges or blind
automatic retries. Preserve its receipt and stop the failing sender first.

For YouTube manifestless Ultra-low playback after reconnection, a video's DOM
seekable endpoint can differ greatly from the actual live edge. Use visible
player Live Latency diagnostics instead of claiming seekable-end minus current
time is end-to-end delay. Check advancing decoded playback and spherical pan
separately; retain human listener and actual device-transition acceptance.
