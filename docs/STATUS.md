# Ambient Room — project status, 10 December 2026

## Current integration work

- The current source snapshot passed107 Node tests and133 Python tests. The
  affected8 Access tests passed again after replacing a reference-photo filename
  in a denial-test URL with a generic name. An isolated production bundle build
  also passes without touching the frozen capture bundle. These are source
  checks, not full-room live acceptance. Alex approved saving this checkpoint
  and testing the previously accepted lamp-only YouTube baseline separately
  while the full integration remains unfinished; event setup is still pending.
- The motion runtime checker now has an explicit `--full-cycle` encoding mode.
  It requires all320 exact ordered20Hz phases and already-complete reference
  receipts bound to the current source, captures and assets. The default remains
  a clearly labelled two-pose diagnostic; it cannot silently stand in for a
  complete cycle. Five schedule/gating and eight reference-progress tests pass.
  Full-cycle output records every phase actually written and requires decoding
  all320 frames before marking that cycle complete. Encoder settings, one-CPU
  affinity, two-second lag guard and fixture rejection are unchanged. The actual
  full-cycle encoding trial has not run, and guest/live acceptance remains open.
- A source-only CheerLights publisher adapter now converts the existing bounded
  fixed-endpoint feed into the exact colour topic's typed retained record. It
  preserves observation time/expiry, rejects stale or out-of-order results,
  coalesces concurrent demand, retries failed writer acceptance and checks the
  fixed deadline before sending. Eleven focused tests pass. It creates no timer,
  connection or credentials and is not wired into an application writer. Actual
  MQTT delivery and shared shelf/tree/collar live acceptance remain unproved;
  no numbered item is closed by this candidate.
- The approved eighteen-topic broker ACL is now staged in the guest,
  with the original backed up and its actual owner/group/mode preserved. It
  grants eighteen exact writes to the publisher and eighteen exact reads to the
  subscriber; the generator's three tests pass. After the separately signed
  reserved-address repair, actual MQTT5 tests delivered all18 allowed topics,
  denied anonymous connections, all18 reader writes and two publisher writes
  outside the list. The publisher received none of the test messages despite
  subscribing to the allowed topics. Outside-topic subscription acknowledgements
  were accepted, not evidence of delivery; no authorized outside-topic seed was
  available, so that reader-denial proof remains open. Item4 is not closed.
  No physical control or retained test publication occurred.
- The HA publisher remains an uninstalled seventeen-channel candidate;
  CheerLights publication is still a separate pending path. It now requests a
  bounded queued run instead of repeatedly restarting the batch, reads values
  when each action executes, and checks its fixed deadline before every send.
  Ten local tests pass, including cutoff boundaries and rejecting boolean
  numeric attributes. The running HA server validated all trigger/condition/
  action blocks and rendered all seventeen payloads into contract-valid records:
  two confirmed light bindings, seven manual helpers and eight explicitly
  unknown unbound channels. This made zero configuration writes, physical calls
  or MQTT publications. It is not a full top-level configuration/install check
  or evidence of actual queue behavior/latency. A failed standalone validator
  was corrected to use the running server's supported validation API rather
  than bypass HA's registered-event-loop guard.
- The separately signed saved-firewall restoration is staged and its exact
  resulting digest verified. Host/guest stop controls were checked during
  staging. The guest has since booted once: init settled, the actual firewall
  loaded with default-drop chains and passed in-guest syntax checking, and
  host/guest stop timers are active. Both encoders and relay remain inactive.
  The original single boot is consumed. The broker now passes actual startup
  checks; both encoders and relay remain inactive.
- Alex confirmed reserving the observed DHCP address and signed its repair.
  The dedicated listener, project hostname mapping and HA bridge now agree.
  The CA and leaf were renewed with unchanged keys through the existing trial
  shutdown; only project trust files changed. Positive IP/DNS TLS and negative
  wrong-name/untrusted-CA checks passed from guest and HA. The saved/live firewall
  needed no edit: its existing rule already constrains HA's source and port
  without pinning the guest destination. ACLs, limits and stops are unchanged.
  One supported HA MQTT restart completed with unchanged add-on options, and an
  actual bridge TCP connection is established. An initial guest repair failed a
  follow-up check and rolled back; the corrected startup gate waits for socket
  readiness rather than assuming an active service is ready. The original exact
  exception was not retained, so its root cause is not claimed as proved.
  No router write, static address, extra boot or broadcast occurred.
- The previous YouTube event is finished. A replacement-event approval document
  has passed its format/digest check, but is not signed; no replacement event,
  key or broadcast has been created. Preparing it was the selected scope.
- Two original synthetic fixtures (pets and racing, with Christmas, both
  printers, rain and heating) now export all320 distinct phases of their
  sixteen-second20Hz cycles. All restored
  full-frame hashes match the captured references, and a finite1080p/20fps H.264
  encode/decode verifies all320 output frames. A bounded one-frame compressed
  loader rejects fixtures by default; fifteen new loader/packer/finalizer tests pass.
  This is local fixture qualification, not a complete live-state catalogue,
  deployed sender, listener/visual acceptance or guest resource proof. The
  combined/parameterized state coverage remains open.
  No additional numbered item is closed.
- The joint lamp/RGB lighting diagnostic now matches all twelve held-out cases
  within one display-channel step in each of two full-scene contexts, with no
  negative predictions. It includes lamp-times-colour terms and a separate
  unknown-colour neutral basis. This is fixed-pose evidence only; a bounded
  parameterized moving renderer and actual guest/stream acceptance remain open.
- A bounded frozen-pose lighting component now applies lamp masks and live RGB
  without keeping all28 full-resolution response planes resident. Twelve actual
  reference transitions and240 encoded/decoded1080p/20fps frames retain the
  earlier one-step display match. Profiling found expensive decompression and
  repeated native-buffer allocation/copies; reusing a bounded workspace for the
  existing OS LZ4 library measurably improved it. Fifteen focused tests pass.
  Moving geometry and guest acceptance remain incomplete. No deployment
  or additional numbered closure occurred.
- The off-writer lighting worker passes seven coalescing/freshness/failure/
  shutdown tests. Its first paced one-CPU test used the existing veryfast encoder
  settings and original AAC, but failed state-delivery acceptance despite decoding
  all320video frames. Decoded-frame evidence shows early changes lagging. A worker
  thread alone was not sufficient. The correction below reduces per-change
  decoding; no encoder lag guard, resource limit or live service changed.
- The schema5 incremental fixed-pose response now reads only changed terms,
  choosing a cheaper absolute rebuild when appropriate. Bounded hashed blocks,
  float64 accumulation and transactional commits preserve the previous frame on
  failure; 27 focused response/codec/worker tests pass. Twelve held-out full-frame
  references still match within one display level, with no pixels beyond that.
  The corrected one-CPU paced trial delivered all eight requested generations
  across320 decoded1080p/20fps frames: maximum request-to-write1.054s,
  maximum pacing lag0.0101s, combined CPU0.6131s per video second and observed
  Python+encoder RSS sum289932KiB. Decoded interval-end comparisons support the
  intended states, but two near-identical states have weak visual separation.
  Original gentle AAC packet bytes and nonzero decoded audio are verified;
  exact cyclic packet order is false because FFmpeg skips the source's initial
  negative-PTS1024-sample priming packet on its second loop. Listening/seam
  acceptance remains open. This is frozen geometry on the workstation, not a
  full moving renderer, actual guest cgroup, network or audience acceptance.
- Adjacent motion phases now have a full joint-light comparison. The exporter
  accepts an explicitly bounded phase while preserving its original defaults,
  resumable context checks and all40 basis/reference captures. At1.25s and1.30s
  in the same pets context, exact signed coefficient changes round-trip through
  cropped LZ4 blocks and restore every compiled coefficient value. All12 new
  held-out full-scene references retain maximum display error1 with no pixels
  beyond that. The diagnostic measures1598403 compressed bytes across301 blocks;
  no nonzero changes are discarded. Three phase-design Node tests and three
  sparse-diagnostic Python tests pass. This is two-phase feasibility evidence,
  not a moving loader, full-cycle state coverage or a performance result.
- A schema6 motion loader and packer now implement that sparse path. Each
  phase binds to the exact reference response and source/context; changed blocks
  are bounded and hashed. Missing phases are rejected, not substituted, and
  partial fixtures are refused by default. Failed transitions retain the last
  immutable output. The reference coefficients are checked against the original
  anchor capture before packing. Thirty-five focused Python tests pass.
  The first paced two-phase trial failed the unchanged lag guard; profiling
  isolated whole-band display mapping as the largest cost. Mapping only exactly
  changed pixels corrected it without discarding changes. The corrected trial
  retains24 full-render comparisons within one display level, and decodes all320
  frames at1080p/20fps using the existing veryfast encoder, one-CPU affinity and
  original AAC stream copy. Maximum pacing lag0.0766s, combined CPU0.7915s per
  video second; observed Python+encoder RSS sum279716KiB. This alternates only
  two poses with fixed lighting: not a full cycle, concurrent lighting-change
  proof, actual guest cgroup, audio listening or live deployment acceptance.
- Prepared lighting now hands a committed read-only reference buffer to the
  motion writer. Later worker updates cannot mutate a retained snapshot; the
  hand-off has explicit exclusive ownership and accounts for one retained
  generation. Selection checks expiry before and after composition. Event-gated
  tests exercise motion while the worker has already committed a newer state,
  freshness renewal, invalid snapshots and expiry during composition.
  A combined trial initially passed but the final-expiry-guard candidate failed
  the two-second lag guard; both receipts are retained. Profiling identified
  RGB-axis dirty-mask reduction as avoidable work, replaced with three exact
  channel comparisons. The corrected candidate delivered all8 lighting
  generations across320 decoded1080p/20fps frames: maximum request-to-write1.873s,
  maximum pacing lag0.529s, CPU0.9475s per video second, observed RSS sum321400KiB.
  All24 reference comparisons still match within one display level. CPU headroom
  remains narrow; one finite success is not a robust full-cycle or guest
  qualification. No additional numbered item is closed.
- Motion packing now checkpoints completed phases and resumes only an exact
  source/reference/phase plan. Saved metadata and payload hashes are verified;
  conflicting outputs and already-finalized bundles are preserved, not replaced.
  It yields between phases before the existing workload deadline. Metadata
  discovery no longer rehashes the entire raw cycle on every invocation; each
  actual basis strip is still verified when compiled. Five resume tests plus
  three polynomial tests pass. A controlled-clock stop after one completed phase
  resumed to a byte-identical copy of the earlier two-phase bundle. This is not
  a signal-kill recovery test. The next full-cycle pose at0s also has40 completed
  captures and12 held-out comparisons within1 display level, no pixels beyond1
  and no negative predictions. It has not yet been added to the motion bundle.
- A bounded native-GPU cycle runner now reuses exact completed seed captures,
  saves per-frame cycle progress, resumes one incomplete phase and requires all
 320 exact20Hz poses before declaring capture complete. Source/backend/design,
  grid, duplicate paths and partial-state checks pass8 focused Node tests.
  A phase checkpoint ahead of its cycle index is accepted only when its exact
  prior header/frame-prefix hash still matches; frame files are then verified by
  the capture owner before adoption. The first bounded batch returned normally.
  The resume run saved further work but ended with signal143 without a final
  summary; cause remains unknown. Reconciliation found no surviving isolated
  browser and matching saved capture/index hashes. A six-pose sparse
  bundle passes72 raw full-render comparisons within1 display level, no pixels
  beyond1. These comparisons are not encoding or live acceptance.
- The capture runner now handles SIGINT/SIGTERM explicitly: abort pending work,
  stop only its own isolated browser process group, finish cleanup and save a
  private interruption receipt before returning130/143. Eleven focused tests
  pass. Earlier real in-flight abort and controlled SIGTERM checks passed; the
  origin of the original unexpected signal remains unknown. Normal bounded
  capture subsequently resumed normally; the latest bounded batch ended with
  52 complete poses plus24/40 captures at index52, out of320 required poses.
  A finite four-hour capture workload is now running from that exact catalogue,
  saving between the existing bounded sessions and stopping on failure, expiry
  or lack of saved progress. Its actual first native-GPU capture startup was
  verified. It is capture work, not an agent status watcher or pixel/live
  qualification; no manual concurrent resumption should use that catalogue.
  This does not cover SIGKILL or prove a complete cycle or live delivery.
- Reference qualification now supports `--reference-only --reference-progress DIR`:
  immutable per-pose receipts bind the exact motion/reference manifests, source
  captures and checker/compositor implementation. A bounded run yields between
  poses after150s and resumes its exact completed prefix. Changed plans,
  incomplete cases, out-of-order receipts, symlinks and failed pixel comparisons
  are rejected. Sixteen focused Python tests pass. A real six-pose controlled
  clock yield/resume checked72 held-out renders within one display level, with
  no pixels beyond1; the resumed pass skipped the already-checked first pose and
  preserved its receipt. This is not a signal-kill, pacing, encoding, full-cycle
  or actual-guest acceptance test. Reference-only results now fail explicitly
  when the pixel-error limit is exceeded, retaining failure evidence.

- The eleven-item integration goal remains open. Items **1** (renewal and stop
  controls), **3** (manual virtual helpers), and **10** (local Christmas-card
  placement) are verified; the other items are not closed.
- Alex requested seasonal ambient music in Christmas mode. A separate original
  bell/felt-piano candidate (`soundtrack-christmas.mjs` and
  `public/room-christmas-score.js`) now renders a deterministic43.636s48kHz mono
  PCM loop. The shared `public/room-christmas-pcm.js` preserves the previously
  offered preview's exact WAV digest. A new, unselected seasonal Web Audio
  runtime supports opted-in mode changes, everyday fallback on off/stale,
  volume/mute/pause preservation and at most two fading track generations.
  Its async preparation entry point renders the score on a dedicated worker,
  rather than blocking the scene's main thread for about a second.
  Twelve focused tests pass, including the actual worker PCM round trip,
  cancellation/timeout/malformed replies, cleanup, rapid changes and a
  suspended-tab scheduling gap. Audio graph tests use doubles, not an actual
  browser/listener. Fully decoded AAC/MP3 previews already show no clipping;
  perceived loudness, audible transitions/seams, browser worker policy and
  listener acceptance remain unproved. The candidate is not imported by the
  room page, not connected to HA and not selected by YouTube. No served scene
  bundle rebuild, live media replacement, sender restart or source push.
- Item 10 was visually checked in a fresh isolated Brave profile: all nine
  cards sit on the exposed guest wall between wardrobe and doorway. The same
  finite preview check passed wardrobe, pet, racing, panel-scroll and credit
  checks. This is local evidence, not proof of hosted or broadcast deployment.
- A typed eighteen-channel contract, whole-room Worker route and browser
  subscriber have passed local tests, including a real local Worker/WebSocket
  runtime. Access remains read-only. The room page still selects the lamp-only
  live path; the whole-room candidate is not deployed.
- A local opt-in `ambient-live=room` scene binding now projects the full feed
  without preview defaults and disables viewer state controls. Existing lamp,
  pet, Christmas, racing and wardrobe visuals accept observations; unsupported
  or expired data is labelled unknown. Unknown wardrobe state retains its last
  model pose, not a claim about the real door. Missing daylight uses neutral
  model lighting. Monitor, printer, weather and heating visuals are now local
  candidates; real-source mappings and end-to-end live acceptance remain open.
- In full-room mode, one feed colour drives shelf/tree/collar; no parallel
  browser CheerLights request can mask a missing MQTT colour. Synthetic isolated
  Brave checks passed initialization, independent light transitions, unavailable
  modes/pets, read-only controls and disconnect. The check exposed and fixed
  browser timer receiver binding in the subscriber. Twenty-eight focused Node
  tests and the bundle build pass. These are local, synthetic checks only.
- Original project/code/printing/music monitor textures are now distinct, with
  explicit off/unknown/unavailable screens. Independent printer indicators show
  state and valid progress, animate printing heads and hide stale print objects.
  Bay windows support cloud/rain/storm layers; radiators show heating demand and
  a bounded temperature with its unit. Temperature alone never implies heating.
  These remain observations/illustrations, not commands or exact machine motion.
- Thirty-two focused Node tests and a fresh isolated Brave all-eighteen-channel
  check pass. The local synthetic overview in
  `artifacts/whole-room-instruments-local.png` was visually inspected. This is
  not proof of actual HA sources, website deployment, stream frames or guest
  resource qualification. The streaming sender still uses lamp-only frames.
- Full-room stream work has started: a typed render plan and sparse CPU
  compositor pass six new Python tests (25 with the existing transport tests).
  Loopback-only offline export now accepts a whole-room snapshot and can write
  genuine spherical frames or named transparent object layers. Opaque Panda
  export pixels match the full reference; absent Panda exports are transparent.
  Complete atlases, alpha/shadow/light-spill composition, sender integration and
  actual guest qualification remain open. See
  [renderer work](full-room-streaming-renderer.md); no live cutover occurred.
- Reconstruction caught a partial-edge defect in separately exported object
  alpha layers. Signed scene-linear differences from joint full-scene captures
  now reconstruct two synthetic production-resolution motion cases exactly,
  including shadows. Disjoint tiles carry the exact background digest; overlap
  and wrong-context changes are rejected. Both cases also pass finite local
  H.264 encode/decode checks at1080p/20fps. These are four2Hz animation samples,
  not smooth complete state coverage or guest/live acceptance. Thirty-seven
  focused Python tests pass. No live source has been replaced.
- The exact-state asset loader has44 focused Python tests; diagnostic fixtures
  are rejected by default. A finite1080p lighting test measured all16 lamp
  combinations within one display-channel step of their full-scene references.
  A quadratic scene-linear RGB model matched three held-out colours within one
  step as well. This is one fixed pose/context, not joint light/RGB/animation
  qualification. Unknown CheerLights now clears prior material colour to an
  unlit neutral appearance; the local build and50 focused room/capture Node tests pass.
  No live cutover or additional numbered closure occurred.
- Offline export can now use the workstation's existing graphics acceleration
  without a sandbox bypass, driver installation or guest changes. Actual backend
  identity is recorded; a requested native backend must not silently fall back
  to software. The framed capture pipe now assembles responses in linear time,
  retaining the32MiB bound and malformed/oversize/process-failure handling.
- Character motion, racing, printer heads, rain and heating now share a seamless
  sixteen-second period. Unit tests cover periodic poses and forward lap counts;
  two complete1080p/shadow-enabled scene fixtures have byte-identical start/end
  frames. This does not yet export/encode every frame of a20fps animation atlas
  or qualify all live state combinations or actual guest playback.
- The Python MQTT reader/relay now has matching contract tests, exact-topic
  subscriptions, reconnect/replay guards and latest-only snapshots. A retry no
  longer sends a snapshot retained across disconnection. Nineteen focused Python
  tests passed; the earlier Worker/contract checks passed 23 focused Node tests.
- The container is running; its original permitted start is consumed. Offline
  preflight found that prior runtime-only broker/relay firewall exceptions are
  absent from the saved base rules. Their exact separately approved restoration
  is now saved and loaded, as described above. Keep applications off while
  resolving the observed DHCP/listener address mismatch; do not retry an
  unchanged failed broker start or silently rebind it to another address.
- Physical bindings and test receipts stay private. The small-lamp mapping is
  confirmed and cleaned up. A separately authorised finite RGB test succeeded
  and restored the original sound-reactive mode. Some other light mappings are
  still unconfirmed; they must remain unknown rather than guessed.

## Recorded baseline — 9 December 2026

## Working
- Loopback-only 2D H.264/HLS scene with optional original encoded music.
- Interactive approximate 3D room, including corrected sofa/table placement,
  orbit and fixed-position look-around, simulated lighting and original audio.
- Static spherical video capture, H.264/AAC encoding and local 360° player.
- Lightweight unprivileged-container packet-copy sender with verified RTMPS,
  non-root service identity, confined runtime credentials and finite stop timers.
- An unlisted YouTube trial demonstrated actual playback and viewer-controlled
  look-around. Alex confirmed hearing the original gentle music.
- A requested original synth-metal trial was tested and briefly streamed; Alex
  preferred the gentle music, which was restored. Both generators are retained.
- Reusable project-local skills document creation, streaming, audio acceptance
  and the proposed one-lamp digital twin, with P0 Hans credit propagation.

## Remaining delivery gaps
- The earlier lamp-only state path does not establish a whole-room digital twin.
  Actual expanded broker permissions, HA publication, relay activation, scene
  bindings and full-room streaming still need end-to-end acceptance.
- Viewer-to-home control is deliberately absent, not a feature to enable as part
  of this read-only integration.
- Geometry is approximate, not photogrammetry. The streamed picture is a static
  loop, not live scene-state animation.
- Past YouTube trial acceptance does not prove a current feed, full-room
  animation, or present audience latency. Check the existing event before
  starting its sender; do not silently create another event or key.
- This is a finite prototype, not an unattended production service. Review its
  existing shutdown deadlines and privacy/security requirements before reuse.

## Earlier baseline validation and continuing privacy rules
The original six automated Node tests passed, including deterministic rendering, attribution,
real H.264/AAC decode, loopback request boundaries and both soundtrack generators.
Sender tests exercised packet timestamps, real-time pacing, deadline handling and
untrusted-certificate/wrong-hostname TLS rejection. Source changes are locally
self-reviewed, not independently reviewed or approved by Preloop.
Reference photos, readable household screens, credentials, personal entity IDs,
guest addresses and private deployment receipts are outside public source.
Detailed validation: OFFLINE-DEPENDENCY-REVIEW.md and SOURCE-REVIEW.md.

GPL-3.0-or-later. h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk.
No Hans code, artwork or recordings were copied. Assisted-by: Briar.
