# A room that reflects real devices

SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/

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

Use the running HA server's supported validation API for triggers, conditions
and actions, plus bounded actual template renders. Importing its schema in a
standalone Python process can fail the registered-event-loop guard even inside
an ordinary asyncio loop; diagnose that harness failure rather than disabling
the guard or declaring the candidate invalid. Block/template validation is not
a complete top-level configuration check, installation, actual MQTT delivery or
queue/latency acceptance. Keep those deployment gates explicit.

## Acceptance before expanding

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

Avoid enumerating every possible RGB, temperature and progress value into an
exact-state atlas. Qualify parameterized visuals against full-scene references.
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
