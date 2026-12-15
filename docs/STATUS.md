# Ambient Room — project status, 12 December 2026

## Latest delivery evidence

- Music-preset motion sampling, 12 December: the single-pose exporter now accepts
  an explicit finite animation time, retaining time zero by default. Resume
  checks bind that time as well as source, room and graphics backend. All 202
  JavaScript tests pass, plus the existing music-reference script regressions.
  A small two-phase current-scene sample is running; this is not a full-cycle
  rebuild or moving-room acceptance. The preceding frozen-pose Rust check passed
  all 24 forward/reverse lighting cases byte-for-byte against Python and within
  one display level of the independent captured references. It used one CPU,
  512MiB RAM/no swap, peaking at 299.5MiB. Those results do not qualify animation,
  audio/player clocks, guest operation or YouTube.
- Opaque panorama export, 12 December: the first corrected-scene single-pose
  capture failed strict reference validation because 24,275 pixels had alpha
  0.99951171875 rather than 1. The panorama now declares complete coverage only
  when the scene has an opaque colour background; transparent object exports
  retain sampled coverage. An actual hardware comparison reproduced the old
  full-room reference exactly, then found zero RGB changes and zero partial
  full-room pixels after the fix. The separately captured status layer remained
  byte-identical, including 205 fractional-alpha pixels. All 200 JavaScript
  tests pass. New source-bound single-pose lighting samples and numerical checks
  are in progress; the rejected captures are preserved, not modified or admitted.
  This does not qualify animation, native lighting, audio, guest or live video.
- Prepared-context transitions, 12 December: supported non-player room changes
  retain one immutable, still-valid previous image labelled Updating room while
  the next native context loads. The writer counts these frames separately;
  they are not current-state frames. Unknown contexts, expired observations,
  failed rendering and changed-source assets are not admitted by this fallback.
  Player catalogs deliberately do not cache audio-clock-dependent pixels.
  All 554 Python tests pass, including actual Rust subprocess transition and
  retirement checks. A separate local synthetic writer smoke encoded/decoded
  240 frames at 1080p/20fps: 160 current, 80 context-updating, zero holding,
  unavailable or black frames, with ordered nonzero AAC. This is not full-room
  or guest qualification. Matching corrected-scene assets and full integrated
  lighting/animation/music/resource acceptance remain outstanding. Printers are
  deferred at Alex's request; no full capture or live-stream change was made.
- Remaining-work update, 12 December: all 199 JavaScript tests pass after fixing
  the Cloudflare test clock, without changing production trial expiry or auth
  checks. The native-player ownership fixture now exposes the current renderer
  presentation interface and explicitly tests that updating lighting cannot
  pass startup priming. With the existing native binary, all 547 Python tests
  and 108 script tests pass. Rust passes 15 tests; its separately invoked
  exhaustive numerical test remains explicitly ignored in the ordinary run.
  A new read-only-credential CI workflow runs these source checks, not household
  access, full-scene recapture, constrained guest acceptance or deployment.
  Main protection/actual CI/merge must still be verified before closing item9.
- A finite read-only check of the previously confirmed HA sources succeeded.
  Both printer status/progress sources currently report unavailable; no idle
  state was invented. The ceiling and soldering-light mappings remain
  unconfirmed. This is not completion of item3 or proof of all18 MQTT inputs.

- Source checkpoint, 12 December: the basic synthetic Rust-backed preview has
  been deployed and checked in the actual YouTube viewer at 1080p with spherical
  viewing. This supersedes older pending-deployment notes below, but does not
  close the full-room integration plan. The native preview pipeline overlaps
  bounded rendering and encoding; lighting updates retain still-valid previous
  lighting until the current generation is ready, without changing expiry or
  lag guards. Guest launcher qualification produced 1200 room frames, no
  holding/unavailable frames, ordered video/audio, maximum lag 1.152 seconds
  and peak memory about 290 MiB with no memory-limit/OOM events. A separate
  lighting stress run exercised all 320 motion phases and 15 lighting stages
  with no black/holding/unavailable frames. Neither is full-twin acceptance.
- Local visual corrections: transparent, non-emissive bay glass and clearer
  rain with explicitly modelled exterior scenery; wardrobe starts closed;
  revised task-lamp head and A1 orientation; larger concise heating labels;
  working monitor/laptop fronts face the fixed broadcast origin. Grey cushions
  stand upright in the same orientation as the white cushions, following
  Alex's correction. Approved couch frames and door location are preserved.
  The build, focused geometry tests and isolated browser preview pass.
  Earlier actual-origin captures checked the other visual corrections; the
  subsequent cushion correction was checked in the local browser preview.
  These visual changes are NOT on YouTube. Alex explicitly deferred the
  expensive full stream rebuild; do not start it as part of source publication.
- Publication is a development checkpoint, not a release or full qualification.
  The wider JavaScript suite has known Cloudflare-preview failures; those
  remain unresolved. Private captures, runtime receipts, household bindings and
  credentials are not source artifacts. Local self-review is not an independent
  review or a claim that merge/CI gates have passed. The remaining work is the
  adopted twelve-item plan in DIGITAL-TWIN-PLAN.md, adjusted for the basic
  preview already being live and source publication when actually verified.

- Continuous lighting transitions are implemented locally: the room keeps moving
  using still-valid previous lighting, visibly marked Updating lights, then swaps
  to the newest prepared generation. Expiry/errors/unsupported contexts remain
  distinct; the writer counts updating separately from current. Startup waits
  still require current lighting. 121focused regressions pass, including a blocked
  native-lighting test and encoder status accounting. The corrected60-second
  actual-writer trial passed:1200distinct decoded frames, zero black/holding/
  unavailable frames, all320motion phases and15current-delivered lighting stages.
  926frames used current lighting;274kept animating with explicitly updating
  lighting. Nonzero ordered AAC survived; maxlag0.654s, peak311.6MiB under the
  oneCPU/512MiB/swap0/Tasks32 limits with no memorymax/OOM. This is localPyAV19,
  not guestPyAV11 or live qualification. Alex requested deployment; renewal of
  the expired basic-preview runtime window is awaiting hardware approval.
  The earlier speed-only attempt failed with232holding frames; modest component
  speedup did not fix the visible problem. Original3840-case proof remains tied
  to its original binary. No deployment or YouTube update has occurred.
- Current corrected-couch source: all320 ordered poses are captured and packed;
  Rust reference validation passed3840 held-out comparisons. The final raw-frame
  cleanup failed after the immutable motion bundle was written; preserve that
  bundle and recoverable references rather than rendering the cycle again.
- A separate60-second local actual-writer trial encoded and decoded1200
  1920x1080 frames with ordered, nonzero AAC audio. It ran under one CPU quota,
  512MiB RAM, zero swap and32tasks:60.038seconds writer time, max lag0.122seconds,
  peak277.3MiB, no memory-limit/OOM events. This is NOT a smooth-stream pass:
  225frames were holding placeholders while lighting prepared, leaving975
  room frames. All15 synthetic light/RGB stages arrived after0.45–1.05seconds,
  but some motion phases were hidden by holding. Preserve the freshness and lag
  guards; improve preparation rather than relaxing acceptance or slowing inputs.
  This fixed-context trial does not qualify monitors, all room combinations,
  actual guest performance, musical listening/seams or YouTube delivery.
- The local test uses an explicitly approved private PyAV19.1 environment,
  not a system or guest upgrade. The actual writer now supports the modern
  audio-template method while retaining the legacy PyAV11 path;24writer tests
  passed, including modern/legacy selection and failure without fallback.
  The legacy path has fixture coverage, not a new actual guest test. Local
  self-review only; no source publication, live deployment or plan-item closure.

- Godot comparison, selected by Alex before further Rust captures: an original
  synthetic couch/lamp/rigid-ball scene now renders in Godot4.8 with software
  OpenGL, actual collisions and two shadow-casting lamp transitions. On the
  Framework, a finite isolated two-CPU/512MiB/swap0/Tasks32 run generated twelve
  seconds at1920x1080 in27.38seconds: about8.8 generated frames/second, not20.
  Peak memory321MiB, peak17tasks, no memory/task-limit events. The initial
  working run took34.49seconds; reducing shadow budgets and explicitly limiting
  the engine worker pool improved throughput but did not meet the target.
  This is offline MJPEG movie output, not a paced H264/audio stream, full-room
  acceptance,360output or a successful container benchmark. CT105 lacks Xvfb
  and was still streaming when inspected; it was not changed. No migration or
  live cutover was performed, and no twelve-item plan requirement is closed.

- Couch cushions: source now places rotated, bevelled cushions on the actual
  seat bounds and clear of the backrest, before cloning the guest couch.
  Alex also requested removal of the unidentified striped object: the modelled
  throw and its bands are now removed from both couches. A fresh full-shadow
  render confirms bare seats with the cushions correctly supported.
  Six couch/layout tests pass and a fresh full-shadow scene render was inspected.
  This correction is not yet in the Rust broadcast: its source-bound lighting
  and motion assets must be rebuilt and qualified before cutover.
  The current bare-seat scene now has forty fresh lighting references. Both
  interaction and encoded frozen-pose response checks pass: twelve full-image
  references, maximum display error one colour level, no pixels above that,
  actual240 decoded1920x1080 H264frames at20fps. This is not a moving-room,
  audio or container/live qualification. Five of320 motion poses are captured
  and compiled; the sixth is partial. A full-resolution pose was archived in
  4.85MB and recovered into forty exact full-frame/strip-verified files; six
  archive integrity tests pass. Compiled-pose retirement now independently
  restores each archive before removing only its exact generated raw frames;
  anchor and metadata remain. Four poses/160working frames were retired and
  remain recoverable. Seventeen archive/retirement test executions pass,
  including refusal of anchors, uncompiled poses, changed frames and retries.
  The finite full-cycle runner now awaits compilation/archive/retirement between
  capture batches; startup was verified on an actual new frame of the sixth
  pose. Full-cycle completion and moving-room/live qualification remain open.
  Latest verified batch has nine compiled/compacted poses. The full-cycle
  numerical checker now restores retired references one pose at a time and
  commits no comparison receipt until temporary cleanup succeeds. Sixteen
  workspace/retirement tests and ten runtime-scheduling tests pass. A real
  archived moving pose passes all twelve reference comparisons through the
  Rust backend (maximum error one colour level, zero pixels above one).
  That is explicitly a two-pose diagnostic, not full-cycle admission; the
  complete animation rebuild and its full-reference check remain pending.
  Before throw removal, the cushion-only lighting response passed all twelve
  reference checks with maximum display error one colour level and no pixels
  above that. Nine animation poses were captured and four compiled; those
  source-bound assets are now superseded, not qualification of the bare-seat
  scene. A private lossless-storage trial recovered all forty frames of
  one pose exactly from 4.85 MB of patches, preserving the raw originals. These
  are offline results, not full-cycle or live-deployment acceptance.

- Alex selected a basic Rust live preview first, titled "Where the Magic
  Happens", while the complete digital-twin plan remains open. Its explicit
  synthetic-scenario launcher now passes an actual60-second container test:
  1200 decoded1080p20 frames,2815 ordered nonzero AAC frames,zero holding frames,
  maximum rendering lag0.063seconds. The512MiB limit was reached without OOM;
  sustained live stability and memory headroom remain unproved. Four scenario
  lifecycle/freshness tests pass. The sole container sender is now delivering
  this basic trial to its approved unlisted YouTube event. Actual viewer
  playback advances at1920x1080 with spherical controls; Studio reports Excellent
  and End stream. Listener confirmation and end-to-end latency remain outstanding.
  This is synthetic scene state, not live household telemetry, and does not
  close the full integration plan. The earlier monitor capture job stopped
  after six poses; it is not running.

- Item4: a new bounded read-only container observation received all18 exact
  MQTT topics as fresh, wire-valid records, including CheerLights. Four records
  remained unknown/unavailable: ceiling and soldering lights, A1 Mini and H2C.
  A separate actual reader-socket loss test then cleared the snapshot to zero
  records and automatically reconnected/resubscribed to all18 topics, without
  manual reconnect, synthetic callbacks, publications or shared-service changes.
  All source timestamps were unchanged and none regressed.17 records remained
  fresh; the quiet CheerLights value had expired and was not falsely renewed.
  Reader/thread cleanup completed before the passing result was emitted.
  This proves actual read-only transport recovery, not independent changes on
  every topic, physical mappings,90s elapsed expiry or whole-renderer acceptance.
  The project skill records the tested procedure; item4 remains open.

- Items1/6/9: the current c60f5a source/full320-phase Rust graph now passes a real
 20-second offline PyAV encode in the existing container:400 decoded1080p20
 frames,938 ordered nonzero AAC frames,zero holding frames,20.0fps and0.099s
 maximum lag. All400 decoded video frames differ; this is decoded output, not
 a claim of400 distinct source phases. The unit retained512MiB/swap0/Tasks32,
 existing two CPUs,AF_UNIX-only sockets,90s hard lifetime and2s lag guard.
 Actual memory peak reached512MiB with844 memory-max events and no OOM; there
 is no demonstrated memory headroom for the remaining monitor integration.
 Source/native/assets were verified before launch; actual H264/AAC packets
 proved startup. Test unit exited0/inactive, sender stayed failed/stopped and
 broker stayed active. Current-source fixed-context writer/audio integration
 is proved, not general states, seasonal PCM/live player, sustained service or
 YouTube acceptance. No numbered goal item closed; no production cutover.

- Items1–2/8: the same monitor-context comparison now consumes committed
  lossless archives, restoring into one invocation-owned temporary directory
  and publishing evidence only after descriptor-safe cleanup. Six ownership,
  hash and failure-path tests pass. Actual phase3 restored111 files, passed all12
  full-scene heldouts with zero changes outside the monitor, and removed only
  those restored copies. Original archive/baseline remain available. This
  extends locality evidence to five poses/60 pairs; runtime admission and full
  cycle qualification remain open.

- Items1–2/8: saved printing-room frames and independently captured music-monitor
  full-scene references now compare successfully at poses0/1/2/120: all48
  held-out lighting/colour pairs have changed monitor content and zero linear
  or display changes outside the existing74×48 screen region. The new offline
  checker verifies exact pose, scene/backend,18-channel context, case ordering,
  actual frame/strip hashes and original player source/artwork; five contract
  tests pass. No running capture bindings or runtime guards were changed.
  This is four-pose locality evidence, not full-cycle bridge qualification,
  arbitrary-artwork admission, complete-workload acceptance or a live update.

- Items1–2/8: the finite320-pose monitor capture/comparison/archive job is now
  running. Startup accepted phases0–2 and proved a new real phase3 capture on
  the pinned scene/backend. Each new pose must pass comparison, lossless
  archival and independent recovery before exact-owned temporary raw cleanup;
  existing reference captures remain untouched. Six cleanup/state tests pass.
  The job verifies signed scope and source bindings between stages and stops
  on failure. Running is not complete-cycle qualification or runtime admission.

- Items1–2/8: the monitor exporter now handles SIGINT/SIGTERM through its
  existing isolated capture signal and waits for browser cleanup. A real stop
  after three committed phase2 cases exited143, preserved the checkpoint and
  left its exact browser child absent. Resume completed all40 cases; its12
  held-out comparisons pass (maximum display error1), all sampling arrays and
  lighting coefficients remain identical, and baseline predictions pass.
  Seven existing refusal/resume tests pass. Completed and resumable phases are
  distinguished even if cancellation arrives during final cleanup. This does
  not establish SIGKILL recovery or complete-cycle monitor/runtime acceptance.

- Items1–2/8: lossless monitor-capture retention and recovery are implemented
  with exact baseline/capture/source/asset hashes, bounded decoding, complete
  layout checks and new output directories only. All10 affected tests pass.
  Actual phase1 evidence:111files,990,085,357raw bytes →5,055,313patch bytes;
  recovery restored every asset, and the unchanged monitor checker passed all12
  held-outs from the recovered directory (maximum display error1, unchanged
  coefficients, baseline predictions pass). Existing originals remain intact.
  This qualifies one real archive/recovery path, not a whole-cycle storage
  ratio, full monitor cycle, runtime admission or live stream. The project skill
  records baseline retention and exact-owned temporary cleanup requirements.

- Items1–2/8: an independently captured adjacent monitor pose (phase1/0.05s)
  passes all12 held-out references, maximum display error1. All seven sampling
  arrays and all28 lighting coefficient planes are byte-identical to phase0;
  phase0 predictions also pass at the new pose. With the subsequent recovered
  phase2 check, there are four sampled poses (0,1,2,120), not320-phase admission.
  The existing runtime phase guard is
  unchanged. Exporter7, comparison2 and cycle-packager5 affected tests pass.
  Two actual capture files also roundtrip losslessly using the installed
  zstd baseline-patch mode; this supports preparing bounded evidence storage,
  not a claim that complete-cycle archive/recovery or monitor integration exists.

- Items1–2: delivered a13.25-second local Rust video preview,265 decoded
  H.264 frames at1280x720/20fps, with visible Hans credit. Silent synthetic
  state, not the live HA feed. YouTube is unchanged. The diagnostic uses the
  explicitly admitted partial motion component, not the complete graph loader.
- Items1–2/5: the current-source capture and compilation now cover every exact
  ordered20Hz phase:320 phases/12,800 captured frames,753,413,556compressed
  coefficient bytes. The finalized manifest is source-bound and immutable.
  All3,840 native reference comparisons pass across the complete cycle, with
  exact-prefix reuse preserving earlier comparisons. This closes capture,
  compilation and numerical comparison for this one room context, not all room
  combinations, integrated monitors, sustained container or YouTube acceptance.
  The real native graph's14 lifecycle/admission tests pass with the actual
  compiled executable (none skipped). The actual full-cycle graph/direct handoff
  check passed: all320 frames are byte-identical and expired state is refused.
  This was unpaced and had no audio/encoder. No runtime browser,
  live service, Home Assistant state or YouTube source was changed.

- Items1–2/8: compared the actual saved phase0 printing-monitor and music-monitor
  room references across all40 paired lighting/RGB cases. Every linear-value and
  display-pixel change is confined to the existing74x48 native player region;
  there are zero changes outside it. All other state, source/backend/camera/pose
  metadata must match. The checker verifies full files and decoded strip hashes,
  pins capture metadata through the comparison and rechecks the scene source.
  Five affected tests pass, including sub-display differences, context mismatch
  and changed-metadata refusal. This establishes only sampled-pose pixel locality:
  no runtime context alias, complete monitor cycle, graph/pacing or live acceptance.
- Items1–2/8: fixed a saved-qualification admission gap in the native monitor
  loader. It now reads qualification.json, checks its pinned hash and scene,
  and requires every exact held-out case to pass display/cube error, channel
  error and native/reference agreement checks before starting native children.
  The report packager uses the same validation. Missing/changed/symlink reports,
  rehashed failed/incomplete/reordered/wrong-case evidence and boolean numeric
  fields are rejected. All78 affected tests pass across two finite suites.
  The actual pinned phase0 package loads and its native children close cleanly.
  This verifies saved evidence and lifecycle, not new pixel comparisons,
  full-cycle monitor admission, pacing, container resources or live playback.
  Existing phase/context/fixture guards remain unchanged.
- 13 December 2026 — this branch supersedes the earlier metadata-only step
  below: the lighting-player configuration optionally admits a pinned complete
  320-phase monitor cycle. Finalisation and runtime share one phase-report
  validator. Every phase requires unchanged coefficients/sampling geometry,
  exact source/backend/baseline bindings and passing spherical AND cube
  references (maximum display error1, zero channels beyond1). Missing cube
  metrics refuse admission; old receipts must be revalidated from saved evidence,
  not filled with assumed zeros. Exporters use shared bounded, no-follow,
  nonblocking regular-file reads and bind the independently checked original
  projection derivation. This is source support, not proof that the complete
  actual cycle, writer/audio clocks, guest performance or live stream passes.
  Configuration and remaining acceptance limits are documented in
  `full-room-streaming-renderer.md` under "Optional full-cycle monitor admission".
- Earlier metadata-only step, retained as historical evidence: Items1–2/8:
  the monitor-cycle report packager then passed all7 affected tests.
  Missing files and symlinks retain the shared loader's ValueError refusal;
  only incorrect test expectations changed. The actual saved phase120 report
  validates against its pinned baseline and12 predictions (max display error1).
  A synthetic320-report packet passes, but no actual320-phase monitor packet
  exists. This packages saved report metadata, not new numerical comparisons;
  runtime admission and guest/live acceptance remain false. No runtime phase
  guard or renderer changed.
- Items1–2/5: compilation has completed265/320 phases in the same source-bound
  candidate (626,948,251 compressed bytes); the finite batch exited0. No final
  motion.json exists yet. The fixed197-phase numerical job finished successfully:
  all2,364 independent full-frame comparisons passed. Exact prefix reuse then
  transferred those197 phases into the265-phase plan without rerendering, with
  68 phases left unchecked. A finite numerical job now owns that plan; startup
  verified new phase197 and its12 comparisons (198 phases total, max error1).
  The original capture remains the sole graphics-work owner. These counts do
  not establish complete-cycle, memory, pacing or streaming acceptance.
- Items1–2/5: added exact reference-prefix reuse, with15 affected tests passing
  (including the actual CLI and same-length payload corruption). It checks
  current source/checker/native/reference bytes, exact old/new phase identities,
  every reused phase payload and all prior comparison receipts before creating
  a new proof destination. The real219-phase compiled snapshot reused66 verified
  phases/792 full-frame comparisons without rerendering;153 phases of that plan
  remain unchecked. Source proofs remain unchanged and reuse provenance is
  explicit. No graph admission, pixel checks for the remaining phases, paced
  performance or live acceptance is inferred. An earlier finite compilation batch
  exited cleanly at219/320 phases (512,601,701 compressed bytes), against a
  226-phase capture plan. On-disk size is not a guest-memory acceptance result.
- Items1–2/5: the current-source Rust motion response now has a fixed, immutable
  197-phase reference snapshot, separate from the unfinished production-cycle
  manifest. The first finite reference batch exited cleanly:16 phases and192
  independent complete1080p held-out comparisons passed. Exact source, reference,
  phase metadata/payloads, native executable and checker identities remain bound;
  successful phase receipts are resumed rather than recalculated. A finite
  application job continues that fixed197-phase plan in bounded batches, verifying
  the signed grant before each. It stops on failure or lack of progress, rather
  than retrying. This is pixel qualification only: no encoder, browser, paced
  performance, actual guest or live-stream acceptance. The complete320-phase
  cycle, matching monitor motion and all requested room combinations remain open.
- Items1–2/8: captured a separate source-matched music-monitor room at phase0:
  all40 lighting cases, exact original scene and hardware backend, with no
  changes to the shared capture/fixture code. Three exporter tests pass for
  exact-prefix resume, changed source/context/backend/bytes refusal and
  conflicting-file preservation. The response was losslessly packed into
  all28 coefficient planes; its geometry now matches the monitor package
  without a printing/music alias. A one-phase motion fixture was also packed,
  explicitly incomplete. The real graph rejected it because MotionFrameRenderer
  requires all320 phases even for fixtures. That refusal is preserved; this
  does not establish real graph, moving-room or paced acceptance.
  The earlier capture/compilation were interrupted by a workstation reboot,
  not left running: capture saved197 complete phases plus25 frames of phase197;
  the packing journal saved190 phases. After checking the absent old owner,
  preserving its stale lock and verifying source/grant bindings, the original
  finite capture resumed at phase197/frame26. No shared exporter dependency was
  changed. The next finite compilation batch exited cleanly at197/320 phases
  (455,171,576 compressed bytes); it remains an unfinished prefix, not a
  complete-cycle manifest. The Rust executable was rebuilt byte-identically after its temporary
  copy disappeared. No deployment, resource change, commit or push.
- Items1–2/8/10: wired the lighting-aware monitor into NativeRoomRenderer and
  the offline configuration loader. Its descriptor binds both component
  manifests, source, geometry and backend; loading does not start preparation
  threads. The graph starts them, owns both providers, and joins all workers
  before closing any native pipe or artwork FD. Failed thread launch, partial
  graph startup and timed-out shutdown are covered. The combined admission
  estimate now includes monitor working generations, and context catalogs keep
  the produced-PCM requirement. Old/new player descriptors cannot be combined.
  Eighty-five affected tests pass, including actual monitor native children and
  artwork files; graph lifecycle tests explicitly stub the full-room base.
  The existing native package still passes all12 independent monitor references
  within error1. This is offline integration, not source/context aliasing,
  full moving-room or guest/live qualification. Compilation's sixth finite
  batch ended cleanly at148/320phases (348,785,316compressed bytes). The seventh
  ended cleanly at170/320phases (390,170,173bytes), plan184captured phases.
  The eighth finite batch resumed190captured phases; startup proved177compiled.
  The first refreshed real-PCM handoff probe hit its offline150-second timeout;
  that failure is preserved. The corrected probe caches the16exact repeating
  static diagnostic bases and now passes all193original artwork keys and lamp/
  colour transitions with exact Python/native byte agreement. It records each
  completed case. That99,532,800-byte cache is diagnostic-only, not a proposed
  sender change or paced acceptance. No deployment,
  resource change or publication; all12 numbered items remain open.
- Items1–2/8: actual accepted Christmas PCM now drives asynchronous artwork
  through AudioClockFrameSource, RoomFrameSource and the complete native
  room/monitor diagnostic handoff. A finite400-second source-clock probe
  covered8000video positions and composed all193 distinct artwork keys, all
  three accepted songs, seven distinct transition artworks, stale-helper
  fallback/recovery and all16 independent lamp masks with four RGB colours.
  Rust filtering/projection/display matches the independent Python path
  exactly on every composed monitor image; unrelated room pixels and the audio
  position remain unchanged. Thirty-four affected tests pass, now including
  audio-clock→room holding/recovery and unqualified-phase refusal. The room
  pose is explicitly frozen atphase0 and
  the everyday loop is explicitly silent diagnostic PCM. Offline preparation
  waits are not paced writer evidence. Full moving-room synchronization,
  actual encoder/cgroup and live acceptance remain open. Motion compilation
  advanced92→121phases (286,884,806compressed bytes) with clean finite yields;
  its latest completed plan held160captured phases. The sixth finite batch
  resumed a172-phase captured prefix; startup proved122compiled phases.
  All12 items remain open.
- Items1–2/8: moved prepared monitor-artwork reads, hashes and PNG decoding to
  a latest-only event-driven worker. The writer selects immutable ready pixels
  without waiting. Missing playback now cancels an older selection rather than
  reusing it; changed audio-second/colour requests supersede earlier work, and
  composition rechecks both lighting and artwork generations. Thirty-two
  affected tests pass, including a deliberately blocked artwork reader. The
  saved native package and complete phase0 room/music handoff each pass all12
  independent references within display-channel error1. These checks use
  explicit fixed diagnostic artwork, not actual audio-clock/live acceptance.
  Compilation reached67/320phases (155,012,679compressed bytes) in its third
  cleanly yielded batch; a fourth finite batch resumed the154-phase captured
  prefix and startup proved76compiled phases. No capture restart, source push,
  resource change or deployment; all numbered items remain open.
- Items1–2: motion compilation can now run alongside the existing finite
  capture. Explicit appendable mode permits only a contiguous unfinished plan
  to grow, revalidates every earlier file/digest, and never finalizes before
  all320phases. Fixed-plan defaults and finalized-bundle refusal are unchanged.
  Fifteen tests pass. Actual current-source compilation advanced0→21→43phases;
  the resumed plan grew133→137captured phases without changing earlier phase20
  metadata/payload hashes. Both finite work batches yielded cleanly. The43
  compiled phases occupy95,324,608compressed bytes; this is compilation evidence,
  not full-cycle pixel, resource, encode or live acceptance. Updated the local
  ambient-room skill with these safeguards. All numbered items remain open.
- Items1–2/8: compiled the current-source full-room phase0 lighting anchor and
  its selective28-plane package. Rust matches independent Python exactly on all
  12 held-out full-frame references, within display-channel error1 of capture.
  The ongoing room capture uses the printing monitor preset, not music: all12
  actual phase0 printing/music reference pairs are exactly identical outside
  the screen region, including scene-linear pixels. Joining the actual native
  room output with the lighting-aware native music monitor also passes all12
  complete music-room references within error1. This is an explicit diagnostic
  bridge, not permission to alias contexts in live loaders. Last bounded capture
  observation:116/320phases complete plus one partial; the finite collector was
  left running unchanged. Full-cycle, actual audio-clock artwork, constrained
  guest and YouTube acceptance remain open; no numbered item closed.
- Items1–2/8: independently captured the monitor's complete28-plane lighting
  basis and12 held-out references at6seconds (phase120). All28 coefficient
  planes and all measured sampling/projection data are byte-identical to phase0;
  phase0 predictions also pass all12 new references within display-channel
  error1. The capture yielded cleanly at35/40cases and resumed only after saved
  payload hashes, source/phase and shared backend probes were rechecked. Seven
  capture-preflight, eight checker, two comparison and three packaging tests
  pass. This proves these two poses, not the complete320-phase cycle. Runtime
  phase guards and live services remain unchanged; no numbered item closed.
- Items1–2/8: packaged the source-bound monitor lighting data and added an
  event-driven preparation worker plus an explicit diagnostic whole-room player
  adapter. Lighting accumulation stays off the frame writer; pending requests
  replace older requests, expired/superseded results cannot publish, and a
  shutdown timeout retains ownership until the worker stops. The actual saved
  package passes all12 held-out references through this new handoff, maximum
  display-channel error1 and zero channels over1; pixels outside the monitor
  remain unchanged. Prepared lighting and returned frames are immutable.
  Monitor tests38/38, player tests15/15 and package tests3/3 pass. This remains
  phase0/fixed original diagnostic artwork, not audio-clock, continuous motion,
  production admission, constrained-container or YouTube acceptance. No numbered
  item closed and nothing deployed; complete-cycle/source-compatible motion
  and real prepared playlist artwork remain next.
- Items1–2/8: a real source-bound28-plane monitor lighting model now predicts12
  held-out screen references, covering individual/combined lamps, new RGB colours
  and unknown CheerLights state. All12 remain within maximum display error1,
  with zero channels over1. Native response accumulation, changing-response
  texture filtering and projection exactly match independent Python calculations.
  The model includes both screen response and its nearby background, rather
  than pasting one frozen bright monitor. Six compiler/contract tests and three
  resume-safety tests pass. A150s capture cutoff was recovered by rechecking the
  frozen source/shared probes and capturing only missing files; no limits were
  relaxed. This is still one captured phase with fixed diagnostic artwork, not
  full-cycle/player/runtime acceptance. Packaging and complete-cycle integration
  remain open; no numbered item closed and nothing deployed.
- Items1–2/8: an explicit Rust `ARMTX003` diagnostic now changes monitor
  base/coefficient response without reloading measured sampling geometry. One
  actual native worker handles all four captured contexts with byte-for-byte
  agreement against the independent canonical Python filter. The original
  four GPU-reference checks remain within maximum display error1 on the new
  binary. Legacy `ARMTX001`/`ARMTX002` paths remain available and their tests pass.
  Fifteen Rust tests pass(one pre-existing exhaustive test remains ignored),
  alongside23 monitor tests,133 native integration tests and5 report tests.
  This is the changing-response kernel, not yet a qualified full light-response
  basis or continuous player: deriving base/coefficient/background from all
  light/CheerLights inputs and joining the full phase cycle remain open. No
  room-loader guard was relaxed; no numbered item closed and nothing deployed.
- Items1–2/8: four actual source-matched prepared-monitor contexts now pass the
  Rust canonical reference gate(maximum display error1): seconds0/6 with lamps
  off and9/11.5 with all four lamps on. Measured UV/LOD, response coordinates,
  projection weights and upload transfer are byte-identical across those cases.
  Screen base, response coefficient and nearby background change with lighting;
  they cannot be reused as a single frozen screen. This identifies the next
  implementation split: shared sampling geometry with a source-bound lighting
  response. The four probes do not qualify the complete animation cycle or all
  lighting combinations, and no existing context/phase guard was relaxed.
  Five new report-contract tests pass. No deployment or numbered-item closure.
- Items1–2: the offline exact-source context selector now has17 focused tests,
  with133 native regression tests passing in total. A real8x4 synthetic Rust
  A→B transition verifies pixels, parameter reuse, and clean retirement of the
  previous native processes/preparation thread before the next graph loads.
  Negative tests cover changed configurations, cross-source/duplicate contexts,
  unsupported/expired observations, failed startup/cleanup, retry suppression,
  wardrobe pose retention and optional-player routing. These are synthetic
  lifecycle proofs, not current-room combination or live acceptance. Graph
  loading/retirement now runs in one event-driven background worker with only
  the latest request pending. The frame path does not wait for that worker;
  slow transitions select holding. Superseded/expired requests cannot publish;
  a shutdown timeout retains worker/graph ownership. Another45 context/frame/
  stream-session checks pass, including holding and recovery after slow graph
  retirement. Full-room20fps/audio/container qualification remains outstanding.
  Items1–2 remain open; no deployment.
- Items1–2: the older corrected motion pack has now completed all320 native
  reference phases and3840 held-out cases: maximum display error1, zero channels
  over1. It is still an unpaced/unencoded fixture, not guest or live acceptance.
  Source comparison rules out a monitor-only bridge to the current model:
  newer Panda settling, Riley stretching and other component changes are also
  present. No source/context checks were relaxed to reuse the old pack.
  A new complete-current-source capture is underway under the existing finite
  cycle runner and signed grant. First batch saved3 complete phases plus9/40
  images of phase3; actual startup/progress was confirmed. Raw full-cycle storage
  is about212GB; available storage at launch was about294GB. Captures/packing
  must remain distinct from the old-source proof and the exact-phase player
  package. No numbered plan item is closed by this reference milestone alone.
- Items1/8: the canonical monitor now has an actual hashed file package, not
  only constructor tests. `pack-room-native-player.py` collects detached arrays
  only after both source-owned native references pass, prepares only the declared
  neutral CheerLights indicator slot, and loads the package through the actual
  native player loader. Both file-loaded images equal the original GPU input
  pixels and remain within maximum display error1; both workers close normally.
  Four new packaging tests and four prepared-source checks pass.
  Integration gap confirmed: the existing corrected motion pack binds the
  soldering monitor's `printing` preset, while this screen package binds `music`,
  and their scene hashes differ. They cannot simply be joined or have their
  bindings relabelled. Source-compatible monitor parameterisation and moving
  room/lighting coverage are still required; no numbered item is closed.
- Items1/8: two source-owned prepared monitor references now pass the original
  maximum display-error1 requirement in Rust (playing and next-clock artwork).
  The PNG and actual GPU input bytes match exactly. Explicit canonical mip
  generation removes the vendor-generated mip discrepancy without reading
  browser artwork, fitting pixels, weakening tolerance or changing privacy
  controls. Rust and independent Python kernels also match byte-for-byte on
  random/black/white textures with32/64-bit response arrays. The native player
  loader accepts an explicit `mip_mode: canonical`; unknown modes reject before
  workers start and canonical failure never falls back to the legacy kernel.
  Fourteen Rust tests pass(one pre-existing exhaustive test remains explicitly
  ignored);21 monitor regression tests and8 player-loader tests pass, alongside
  13 Node display/prepared-texture tests and4 prepared-source checks.
  This is an exact-context monitor/reference milestone, NOT continuous player
  coverage or full-room/encoder/container/live acceptance. Normal browser music
  display and the existing live stream are unchanged; items1–2 remain open.
- Items1/8 follow-up: a diagnostic-only canonical mip implementation now has
  byte-for-byte JavaScript/Python agreement across complete640x360 and odd-size
  chains. Eight Python and ten Node tests pass. However, an actual browser
  round-trip of known opaque synthetic pixels changes244–252 channels by one
  byte before any shader filtering. This invalidates an assumption that canvas
  readback is an exact copy and may contaminate exported player PNGs too.
  The prototype music-display integration was removed, not deployed; normal
  display rendering is unchanged. Canonical mips remain an explicit diagnostic
  option only. Browser privacy settings/flags are unchanged. This is separate
  from the observed GPU-generated-mip discrepancy; neither issue is silently
  accepted as a passing native comparison. Next: use source-owned prepared pixel
  inputs for both the offline reference and native sampler, rather than treating
  altered browser canvas readbacks as original artwork. No numbered closure.
- Items1/8: the current monitor capture includes the retro player and is NOT
  source-identical to the earlier corrected motion bundle. Its strict native
  screen comparison fails at maximum display error2 (allowed1), despite exact
  Rust/Python agreement and bounded/full-cube agreement. Keep that failure;
  do not mix the two sources' assets or weaken the threshold.
  A new finite synthetic GPU mip calibration captures two independent patterns
  at four mip levels using the same CanvasTexture/sRGB upload route. Level0
  matches the independently measured transfer exactly for both patterns;
  generated mips do not exactly match the existing standard-byte model.
  This isolates a filtering-model discrepancy without fitting room artwork.
  Calibration is diagnostic only: no corrected sampler, complete-room encoder,
  guest-resource or live acceptance is claimed. Frozen public bundle and native
  reference-job inputs are unchanged.
- Items1–2: corrected9792e6... motion compilation is complete for all320 phases,
  749192403 compressed bytes; manifesta8f6b3f8... binds the corrected reference
  9f618a8e.... Sixteen real saved renders at four poses/four lighting/RGB settings
  match Python/Rust hashes exactly. These concurrent local runs are not a speedup
  or resource claim. The reference checker now has explicit Rust reference-only
  selection, native binary/adapter binding in resume plans and renderer cleanup;
  Python default remains explicit.19 schedule/reference guard tests pass.
  A finite all320/3840 held-out native reference job has started; first actual
  phase passed12 independent cases with maximum display error1. Do not equate
  startup/packing/sampled agreement with complete reference or stream acceptance.
- Items1/8 progress: offline native config now loads optional exact-phase player
  assets with hashed source/context/backend, measured arrays and prepared PNGs.
  The CLI accepts two explicit prepared playlist directories and passes actual
  produced-PCM metadata to the player through the existing single-writer audio
  clock. Missing audio is an error, not a silently unused player.65 focused tests
  pass: real native sampler/projection and PNG loading, actual playlist PCM/
  clock routing with a fake writer, and success/failure ownership cleanup.
  These tests do NOT qualify a combined native room/encoder. Exact-phase
  restrictions remain: music-preset monitor assets need matching corrected-room
  motion geometry and full-phase coverage. No rights/production admission,
  deployment or numbered closure; items1,2,8,9 remain open.
- Item1 progress: `--room-config` now loads optional diagnostic tall-lamp status
  layers, measured projection and complete native region-motion assets. Exact
  scene/context/backend hashes, raw sizes and immutable arrays are required;
  partial assembly closes owned children.51 focused tests pass, including a
  real Rust projector and failure/ownership tests. Actual file-loaded full graph
  matched12 independent held-out status references with maximum display error1
  and all6 native children closed normally. This uses older720ccc... source,
  not corrected9792e6... room acceptance. No encoder/container/live qualification
  or deployment; player packaging and other-lamp status artwork remain open.
- Items1–2: offline native configuration now checks its complete18-input
  room-context key before loading motion assets or starting Rust. All16 light
  masks and a changed CheerLights colour remain parameterised;13 unsupported
  monitor/exterior/printer/pet/heating/mode/wardrobe changes are rejected before
  the native loader is called. Local runtime/entrypoint/motion-adapter tests:
  23pass, including actual native worker/pixel lifecycle tests. Local source
  self-review only; negative/admission tests are not full-room image coverage.
  Optional status/player file loading, multiple prepared contexts and complete
  corrected-room/container/live acceptance remain open. No deployment changed.
- Items1–2: the corrected9792e6... room's complete320-pose capture is being
  compiled without recapture or changing the frozen public bundle. Motion
  packing now accepts `--scene-bundle`, checking actual selected bytes for
  anchor and every phase through the existing verifier. Default frozen-source,
  fixture, exact-reference, payload and resume-plan guards remain. Eight
  packing/resume tests and three capture-source tests pass, including wrong
  source and mid-read drift rejection before candidate creation.
- Corrected pose0 reference is compiled and selectively split with exact
  coefficient roundtrips. Independent captured heldouts have maximum display
  error1, zero pixels over1 and zero negative predicted channels. A first
  bounded motion-pack batch has committed actual phases for the full320-pose
  plan; it is not yet a complete/current-room/native qualification. No live
  sender, public source or physical device changed.
- Item1 progress: motion and scene-linear status-region LZ4 expansion now run
  in Rust, removing the expanded-block Python-to-child transfer. Parent retains
  exact source/metadata/compressed hashes; native code bounds geometry, LZ4
  lengths/offsets and finite ordered corrections before transactional output.
  No new native dependency, fallback, private-photo use or display-math change.
  Explicit Python comparison still uses its existing OS decoder.
- All201 room Python tests and13 regular Rust tests pass. New compression tests
  cover literal/repeated/random blocks through1920x32, exact reference
  cancellation and malformed/oversize/trailing/nonfinite refusal with correct
  abort/close behaviour. Sixteen saved room renders match prior Python hashes
  exactly for identical scene/motion/reference inputs. Local5.3195s is NOT a
  speedup claim. Binary
  `65940b3f377cd7502c701a246c56d96e2fb488dd0a6034c1396af0706e195050`.
  Exact candidate passed a20s real container encode:400 distinct1920x1080 H264
  frames at20fps timestamps,938 AAC frames with increasing timestamps/nonzero
  audio, no holding,20.268s writer wall time and0.306s maximum lag. No CPU quota
  throttling. Real cgroup peak still512MiB with2463 max events, no OOM; systemd's
  post-exit283.5MiB summary is not the cgroup peak. This improves the measured
  pacing boundary, not memory headroom or full-room acceptance. All these tests
  remain older720cccfd... fixed context, not corrected/general states.
- Item1 progress: `NativeRoomRenderer` owns the native graph and preparation
  workers while retaining `RoomStreamSession` as the observation/audio/single
  encoder owner. A strict synthetic offline config and `stream-twin.py
  --room-config` entrypoint now exercise actual PyAV encoding, not a fake writer.
  The new CLI is offline-only, paced1080p, explicit native executable and both
  qualified holding images; live credential and MQTT paths remain unchanged.
- Initial container motion-only test:80 distinct1080p frames plus AAC in4s,
  zero holding frames,0.617s maximum lag. A20s test decoded400 distinct frames
  with ordered timestamps and nonzero continuous AAC, but needed21.8s wall time
  (18.35fps), reaching1.838s lag and the512MiB cgroup ceiling with1890 max events,
  no OOM. This is NOT sustained20fps acceptance. Limits/lag guard unchanged.
  Source is the older720cccfd... fixed synthetic context, not corrected9792e6...
  or general room combinations. Optional status/player file loaders remain open.
- All197 `test_room_*.py` tests pass, including native owner/config/CLI lifecycle
  coverage and a new strided/read-only wire-pixel regression. Native motion and
  reference pipes now use synchronous contiguous buffer views rather than
  extra bytes copies, preserving ordered arithmetic, abort/commit and workspace
  reuse. Its separate finite container test failed the lag guard at2.008s,
  again hitting512MiB (633 max events, no OOM). No speedup is demonstrated.
  Do not repeat this candidate unchanged or call it full-room acceptance.
- Alex subsequently requested removing the renderer CPU cap and prioritising
  streaming over the synthetic page. CT105 already has two assigned CPUs; the
  separate100% service quota is not a second container. The narrowly scoped CPU
  control-change approval was signed and independently verified. An owned
  drop-in now resets only the sender CPUQuota to infinity within the existing
  two-CPU guest; memory/tasks/identity/hardening and stopped sender are unchanged.
  The same native candidate's finite offline comparison without that quota had
  zero CPU throttling but still failed the2s guard (2.003s), reaching512MiB
  with715 max events and no OOM. After child cleanup,337534976 bytes remained
  in file cache; that is not the peak process/file split. More CPU alone did not
  solve sustained operation. No guest CPU/RAM increase. A shared model/state
  backend for preview and stream is a proposal, not delivered.
- A separate instrumented4s profile failed the unchanged lag guard at2.023s.
  Profiling adds overhead, so it is diagnostic evidence, not a throughput result.
  Only exact live-unit cgroup counters are valid; post-exit systemd MemoryPeak
  and a mistakenly sampled root cgroup were discarded. No numbered item closed,
  no live cutover, new event or repository publication.
- Item1 progress: measured monitor mip filtering/response and final player/status
  display conversion now use Rust by default. Python remains an explicit
  comparison reference. Context/source/freshness checks, separate child ownership
  and immutable output remain. The full runtime/asset integration is still open.
- All1,065,353,217 nonnegative float32 inputs through1 pass the monitor mip
  quantizer equivalence check. Separate dense float64 boundary/random checks pass;
  these are not exhaustive float64 proof. Negative-zero input is covered. The
  monitor keeps its own original exponent and rounding, not the room display's.
- Six saved monitor cases with prepared artwork give identical Python/Rust
  filtering/projection/final-display reports and preserve all outside-screen
  pixels. Prior maximum1 artwork /2 spherical display-level errors remain.
  Build:11 regular Rust tests,185 room Python tests and18 original light/motion
  tests pass. Binary SHA256
  `0fce61a26097929dc8d8f8323297b7ac73953efd6fb57b13f1864a42f5dbcc03`.
  No new container proof, current-scene acceptance, deployment or publication.
- Item1 progress: scene-linear status-region correction accumulation and both
  measured monitor/status projectors now run in Rust by default with an explicit
  executable. Existing source/backend/fixture/freshness checks remain; Python is
  an explicitly selected reference, never a fallback. Separate writer/preparer
  pipes and owned immutable outputs are tested.
- Sixteen saved 210x90 region renders match Python byte-for-byte; the short local
  Rust run was slower (0.1259s versus0.0718s). Six saved monitor cases across three
  contexts give identical reports with Rust projection, retaining their existing
  maximum two-level browser-reference error. These are older source fixtures,
  not corrected-room, full-cycle, container, encoder/audio or live acceptance.
- Current build:10 regular Rust tests pass (the exhaustive numerical test is
  intentionally ignored in ordinary runs),158 room Python tests and18 original
  light/motion tests pass. Binary SHA256
  `32067b598a1e3d3431b8606b4a873bf11e71d1a852441c6aac685d50033e1662`.
  That projection-only build is superseded by the filtering/display build above.
  Item1 stays open. No sender, HA or publication change was made.
- Item1 progress: reference-light preparation now also uses Rust in the selected
  motion pipeline. Source float32 coefficients are accumulated in ordered f64;
  private intermediate values retain the original whole-frame rebase and final
  validation rules. Separate lazy preparation/writer children preserve exclusive
  ownership; caller must join the preparer before closing both. No Python fallback.
- Combined actualCT105 reference/motion core test:16 saved renders match Python
  byte-for-byte, under quota100000/100000, memory536870912, swap0, tasks32.
  Python6.2534s versus Rust6.5145s; actual cgroup memory peaks254996480 versus
  234168320bytes, no OOM/max events. Slightly slower, lower measured memory;
  NOT a throughput improvement, current-room qualification or encoded/live test.
  Source remains older frozen720cccfd..., not corrected9792e6.... Runtime binary
  SHA256f4b6f14988a038393318c74971858fd892c4f7eda6a7c208f44e61722878c3c0.
- The initial reference port was slower; measured transfer/display costs led to
  source-f32 transfer, a bulk f64 response write and exact gamma-code thresholds.
  Nine Rust unit tests and143 Python room tests pass, plus18 original Python
  reference-light/motion tests. Explicit exhaustive numerical qualification checked
  all1065353217 nonnegative float32 inputs through1.0 against the original transfer
  function with zero different codes. Local self-review only under project scope.
  The region/projection port has since progressed as recorded above; broader
  integration and qualification remain open. No sender, HA or publication change.
- Item1 progress: the advanced motion response now defaults to a Rust ordered
  f64 band kernel, preserving exact reference/phase admission, signed corrections,
  dirty-pixel mapping, immutable output and expiry checks. Parent asset errors
  abort/reset a private request; committed output survives and repaired assets
  can be rendered without a process restart. No silent Python fallback.
  Seven Rust unit tests,130 Python room tests and9 Python reference-motion tests
  pass, including the complete9-test motion-loader suite against the real Rust
  executable. Offline packing/reference checks explicitly select Python.
- Saved-motion comparison:16 renders at poses0/25/160/319 and four lighting/RGB
  settings are byte-identical between Python and Rust (905 decoded blocks each).
  This binds the older frozen scene720cccfd... and matching reference manifest,
  NOT the corrected9792e6... room or arbitrary state combinations. Local total
  time was4.4998s Python versus4.5162s Rust: no overall speedup demonstrated.
  This earlier motion-only evidence is superseded by the combined reference/
  motion core check above. Experimental scene-linear status regions remain Python;
  full-room/encoded/live qualification remains open. No numbered item closed.
- Alex adopted the twelve-item completion plan in
  [DIGITAL-TWIN-PLAN.md](DIGITAL-TWIN-PLAN.md) on11December (section
  "Adopted completion plan —11December2026"). This supersedes the older
  eleven-item progress count. Start with full Rust integration and parameterised
  room combinations; separate live-event and publication approvals remain gates.
- Alex explicitly selected Rust following the prototype results. Exact-state
  and animated asset-loader compositor factories now default to Rust in source,
  requiring an explicit approved absolute executable path and caller cleanup.
  Missing/failed Rust is an error, not Python fallback. Offline linear-reference
  checks explicitly select Python. Selection/integration tests invoke the real
  Rust binary;117 Python room tests plus16 asset-loader tests pass. This does
  not by itself port the separate advanced motion/lighting path or change deployment;
  the later motion-band progress above supersedes that source-integration gap.
- Alex locked in the native renderer direction: a bounded Rust compositor
  prototype compared against Python under the existing container limits, with
  offline prepared assets and FFmpeg/libav encoding. No runtime browser, presumed
  speedup or wholesale rewrite. The adopted direction and acceptance checks are
  recorded in `DIGITAL-TWIN-PLAN.md`. The dependency-free Rust prototype now
  exists under `native/room-compositor`, with a private diagnostic Python adapter.
  General full-room state rendering remains unfinished; no live cutover occurred.
- Rust/Python fixed-cohort comparison in CT105:20 alternating1080p saved room
  frames, zero differing channel samples. Python render time4.7606s versus
  Rust+pipe2.0295s (about2.3x for this core test, not the whole stream).
  Source9792e6baca78003b0f557c5f659f5efa61f5b6e7b060f77cc903438ef78fc52c;
  native executableSHA256
  d44b7bf2d6b106f78d02ea98d42037bbc9780443ba416af75cd53c29d297c221.
- Separate finite actual-writer tests in CT105 used the same saved base/lamp
  cohort, original AAC and generation cache for both backends. Both completed
  80/80 encoded and decoded1080p20 frames, with nonzero decoded audio and lamp
  generations at frames0,20,40,60. CPU quota100%, memory512MiB, swap0, tasks32
  were read from each actual cgroup. Python maximum lag0.499s, cgroup peak
  371318784bytes; Rust0.185s and285454336bytes. No OOM/max events. These short
  four-second tests do not establish sustainable full-room performance, general
  parameter coverage, audio-loop/listener acceptance or YouTube delivery.
  systemd-run's summary memory numbers were inconsistent; the figures above
  come from the workload's actual memory.peak, not that summary.
- Current local validation:5 Rust unit tests and114 Python room tests passed,
  including exact pixels, tinted alpha/seam/removal, signed radiance, wrong
  background/overlap refusal and malformed/truncated/oversized wire requests.
  Local self-review under the signed project exception corrected an exposure
  bound that was incorrectly checked after scaling. This is not independent
  review. The frozen public bundle remains unchanged. No commit/push performed.
- The browser route is set aside. Its namespace prerequisite was denied by
  CT105's outer AppArmor profile. A minimal rule passed parse-only validation,
  and Alex signed a separate temporary-policy trial, but it was NEVER applied:
  no policy was loaded, no rollback timer armed and no guest restarted.
- Browser preparation did install13 verified runtime-library/font packages,
  without upgrades/removals/new service definitions. The pinned browser archive
  was downloaded, but extraction twice hit the guest memory limit, including
  the single-thread attempt. The partial private payload, inert host helper
  staging and libraries remain; no browser was launched or registered. Cleanup
  has not been claimed, and no sender or YouTube feed was started.
- Local whole-room session wiring now connects the actual read-only subscriber
  lifecycle to the frame adapter and one writer, retaining original AAC unless
  an explicitly prepared seasonal pair is supplied. Optional monitor playback
  uses the produced PCM clock. All 108 room tests, 9 subscriber tests and 21
  writer/holding tests pass. Transport-injected tests use the real subscriber
  and state parser: exact eighteen-topic subscription, independent typed values,
  denial, disconnect, expiry and recovery. No real MQTT/codec/network delivery
  is established by these tests. Subscriber startup/shutdown cleanup was repaired
  after reproducing partial-start and late-callback failures. These changes are
  local only; no sender restart, asset admission or service deployment occurred.
- Alex selected finishing the full-room integration before broadcasting, not
  a corrected lamp-only shortcut. The actual renderer/compositor and sender
  belong in the container; laptop GPU performance trials are stopped.
- The permanent lamp/MQTT approval keeps the container onboot-enabled with no
  guest shutdown timer. Preserve that intentional backend lifecycle. Website
  and YouTube retain their separate cutoffs; do not restore the superseded
  guest trial shutdown or remove the sender's stop.
- The existing YouTube event is now a completed recording. Approval for one
  replacement unlisted event is prepared but unsigned; no new event exists.
- The corrected-scene reference capture has completed all 320 poses and
  12,800 reference frames. This preserves substantial offline asset work, not
  qualification of a full-room live renderer. The native container renderer
  still rejects unsupported room contexts and unqualified unknown-light
  artwork instead of silently substituting a fixture.
- Historical eleven-item integration accounting: only its items **1**, **3**
  and **10** were closed. That numbering is superseded by the adopted twelve-item
  completion plan; do not transfer these closure numbers into the new plan.
- The protected website's whole-room candidate was deployed on 11 December.
  An authenticated viewer check showed a connected feed with 13 of 18 known
  records. Two unconfirmed light bindings and CheerLights were unknown; both
  printers were unavailable. This is a saved deployment observation, not a
  claim that every source is currently healthy or that physical transitions
  have been verified end to end.
- The YouTube sender was subsequently found failed after repeated real-time
  lag failures. It has not been restarted. The new full-room renderer, artwork
  and seasonal stream audio have not been cut over to YouTube. The existing
  event must be confirmed ready in external Brave before any sender restart.
- A credential-free, network-disabled 12-second test of the installed baseline
  in the guest completed 240 H.264 frames at 1920×1080/20fps, four lamp states
  and decodable AAC. Maximum measured lag was 14ms. This proves that finite
  offline path, not sustained transmission, current playback or full-room video.
- Local-only pacing diagnostics now distinguish the slowest measured call
  between guard checks without printing URLs or exception text. All 43
  streaming unit tests pass; the unchanged two-second guard still stops late
  output. The diagnostics have not been deployed or qualified with actual media.
- The qualified frozen browser bundle is unchanged. Do not run npm build/start/
  test hooks that overwrite it; build candidates separately. No source commit
  or push is implied by these deployment and test records.

## Earlier implementation notes

The following records describe earlier stages and their limitations. Where a
delivery statement conflicts, the latest evidence above takes precedence.

- The current-source response also passes the same 240-frame local video test
  through the existing lossless incremental loader: 0.7616 combined CPU-seconds
  per video second versus 1.2274 for the full-rebuild path, with unchanged
  one-display-level reference accuracy and no pixels over one. Maximum
  transition cost was 0.551s. Nine incremental-loader tests pass. These are
  unpaced fixed-pose video-only measurements, not sustained moving/audio/guest
  acceptance. The moving-scene capture now accepts a separately pinned bundle
  without overwriting the baseline; source/backend/resume gates remain intact.
  The first bounded current-source moving capture saved two complete poses and
  twelve of forty lighting references for the third, out of the required
  320-pose cycle. It ended cleanly with resumable checksummed progress, not a
  complete animation qualification. Warm reference capture averaged about
  1.51s/frame including render/reply conversion; this offline cost is distinct
  from live compositor CPU and must not be reported as live throughput.
- Current-source combined-lighting capture is complete for one pets pose:
  forty frames including 28 basis captures and twelve held-out combinations.
  The offline capture/check/pack path can now use an explicitly saved candidate
  bundle and verify its actual SHA256 without replacing the frozen baseline.
  Three negative/default-source tests pass. Held-out comparison has maximum
  one display-level error, zero pixels over one and zero negative predictions.
  The packed response encoded/decoded 240 frames at 1080p/20fps with twelve
  light/colour changes. This is fixed-pose, unpaced, video-only local evidence:
  1.2274 combined CPU-seconds/video-second is above the one-CPU sender budget,
  and transitions reached 1.913s. No sustained pacing, moving/all-context,
  actual container or live acceptance is implied. Keep YouTube unchanged.
- Alex also requested a separate non-Christmas playlist, drawing on Paul Simon,
  Leonard Cohen, Joni Mitchell, Red Hot Chili Peppers, The Highwaymen and Johnny
  Cash. A read-only sample of his open Spotify Liked Songs supplied further
  personal references; the private collection was not copied into public
  source or modified. Those protected tracks are listening references, not
  cleared broadcast media or automatically approved new arrangements.
- Alex accepted the first three laid-back arrangements, asking for cleaner
  polish, and selected all twenty further repertoire choices. The owning
  PLAYLIST.md records 23 selections/concepts, their stable choice numbers,
  soldering-desk monitor placement and the distinction between selected titles
  and unheard arrangements. Nothing here proves a deployed playlist/player or
  new YouTube audio. Protected requested songs remain pending rights, not
  supposedly cleared by changing their melodies.
- Alex rejected the pointed bright-MIDI treatment and requested laid-back,
  jazzy revisions of only the first three before further tunes or integration.
  Separate `--laid-back` previews now use mellower electric piano, slower tempi,
  extended chords and light swing. The future playlist target is 10–20 mostly
  chill ambient tunes, including Christmas selections and occasional upbeat
  tracks. Green Onions is a feel reference/potential licensed addition, not a
  cleared track. No musical listening approval or new live selection yet.
- Current scene artwork passed five hardware-GPU full-sphere reference smoke
  captures (Christmas/pets, motion, Christmas off, race and identical-state
  reversal). An explicitly supplied in-memory bundle lets the offline exporter
  capture current source without replacing its frozen baseline. The baseline
  remained byte-identical; current-source full-cycle/all-context/compositor/
  encoder/container acceptance is still open. No live cutover was made.
- Three separate MIDI-themed Christmas tune previews are generated privately:
  Jingle Bells (42s), Deck the Halls (39s) and Silent Night (65s), with WAV,
  MP3 and standard MIDI files. All MP3s fully decoded with finite, nonclipping
  samples. These are new oscillator-based performances/arrangements of historic
  public-domain melodies, not sampled commercial tracks or approved recordings.
  Alex explicitly wants to review them before playlist/room/player integration;
  no new music or monitor source is selected by the delivered room or sender.
- Alex adopted the quiet-discovery design aim in DIGITAL-TWIN-PLAN.md:
  understated real-world details, a replaceable retro player monitor showing
  the actual playlist/now-playing track and restrained EQ, and recognisable
  Christmas tunes in soft old-school synth sounds. “Sleigh bells jingling”
  means Sleigh Ride, not just percussion. That song needs rights confirmation;
  new arrangements of verified public-domain tunes are the initial direction.
  The earlier subtle original winter score was rejected by Alex; its technical
  test below is historical evidence, not listener acceptance of the new aim.
- The optional seasonal audio source passed a local 100-second original
  PCM → AAC → decoded-PCM check, including Christmas selection at 2 seconds,
  everyday at 50 and Christmas again at 54. Decoded sample peak was 0.1171
  and correlation with the source was 0.99988. This is audio-only evidence:
  actual PyAV integration, constrained-container resources, musical loop/fade
  listening acceptance and live delivery remain unqualified. The generated
  Christmas WAV is available privately for Alex's listening approval. No live
  entrypoint selects the optional source and YouTube audio remains unchanged.
- Alex signed the MQTT/Christmas supplement. The receive-only public bridge
  received a valid retained hex colour, the private bridge forwards eighteen
  exact topics, and the two new state publishers passed the complete running
  HA configuration check before supported reload. The permanent tall publisher
  and existing automation YAML were preserved. Christmas is now on with an
  initial-on helper default. The independently scheduled bridge rollback keeps
  the existing trial cutoff; no resources, physical commands or deadlines changed.
- Actual read-only container observation received eighteen wire-valid topics:
  seventeen fresh records and one expired CheerLights record. Fixed the room
  adapter to accept the permanent lamp's UTC `+00:00` legacy timestamp as well
  as `Z`; other offsets remain rejected. Quiet colour input still expires,
  rather than being renewed by a local timer. The two unconfirmed lights and
  currently unavailable printers are not fabricated known states.
- The protected whole-room website is deployed and receives actual signed
  whole-room relay data. External Brave verified connected state, Christmas on,
  thirteen known values and honest missing/unavailable labels, with read-only
  controls. The new scene includes the angel/twinkle and wall/door corrections.
  A packaged Brave check with synthetic observations separately verified the
  scene and independent sidebar scrolling under the unchanged policy. The first
  relay activation failed its delivery gate and restored the old selection;
  the subsequent diagnostic candidate delivered successfully. The original
  failure's precise cause is unproved; do not label it a diagnosed code fix.
  YouTube remains on its previously accepted renderer and everyday soundtrack.
- Christmas source now uses an original cream/gold angel topper and a gentle
  four-second, independently phased bulb twinkle (65–100% brightness, unchanged
  CheerLights hue). Preview Christmas defaults on; an explicit off still wins.
  The wall/header seam is closed in source. Sixteen focused geometry/state/
  Christmas tests pass. A further twenty-one Christmas/audio-controls/score
  tests pass, including the actual Panda collar, shelf and all tree materials
  sharing one colour and returning to neutral/unlit on stale input. Fixed the
  fallback poller's stale-colour albedo retention. The website deployment above
  now uses these changes; the tests do not qualify updated broadcast artwork.
  Seasonal browser controls already exist; YouTube still uses its accepted
  everyday AAC. Seasonal sender selection and audible acceptance remain open.
- A separate sixteen-channel HA publisher can now coexist with the permanent
  legacy tall-lamp publisher without two writers/schemas on its topic. It uses
  a distinct project automation ID, excludes the tall-lamp trigger/topic and
  preserves per-send deadlines, freshness, exact topics and bounded queueing.
  Seventeen publisher tests pass. The running HA server validated all blocks
  and rendered sixteen wire-valid payloads from the confirmed private bindings;
  the two unconfirmed lights remain unknown. No configuration was installed
  or message sent by that validation. Deployment has a newly confirmed gate:
  the native HA bridge forwards only the tall-lamp topic. Adding the approved
  component topics needs its bridge configuration reloaded through a shared
  MQTT add-on restart, which needs explicit operation coverage. Bundle this
  with the pending CheerLights MQTT amendment rather than bypassing the bridge,
  interrupting the shared add-on silently or installing a publisher whose
  messages cannot reach the room broker.
- The missing actual outside-topic reader-denial test now passes. A temporary
  exact-topic synthetic write was broker-accepted; the read-only room client
  received both allowed-topic controls and no canary in the finite observation
  window. SUBACK success alone was deliberately not treated as permission.
  The original ACL digest/ownership/mode were restored and the broker remained
  active before the independent rollback timer was cancelled. No retained
  messages, physical commands, reader grants or network changes were made.
  The first attempt failed at TLS connect because three production clients
  plus two test clients exceeded the unchanged four-connection limit. The
  corrected test briefly paused only the web relay, with its recovery included
  in the independently armed rollback. Fresh relay-to-Worker delivery resumed
  (HTTPS148ms); the YouTube sender stayed active. This closes the missing
  broker test, not a further full-integration numbered item.
- Alex corrected the room doorway: it belongs around the corner on the
  working-couch wall, not the guest-couch wall. Source now has a quarter-turned
  doorway assembly there, an actual opening in wall/skirting and a closed old
  opening. Six focused geometry/layout tests pass. A separate loopback design
  preview builds in memory; the frozen bundle and streaming artwork are not
  overwritten. Browser-assisted inspection is blocked by that preview's
  cross-site request denial; human visual acceptance and regenerated stream
  artwork remain pending. Existing old-source capture proofs do not qualify
  this changed geometry.
- The signed recovery supplement has now verified successfully; earlier signing
  failure statements below are historical. The website relay's three-hour
  runtime limit has been replaced with finite remaining time to the unchanged
  website expiry, backed by an independent exact-service stop timer. Restart
  remains disabled, with the same identity, credentials, CPU/memory/task limits
  and source cutoff. Actual application startup and fresh HA/MQTT state delivery
  to the signed Worker route passed; HTTPS took152ms, source age5925ms at send.
  The authenticated Brave viewer shows tall-lamp live-on/read-only status.
  This repairs relay lifetime, not a physical-transition test or full-room
  completion. CheerLights external MQTT still needs its separate amendment.
- The qualified1080p recovery entrypoint is now deployed in a separate
  root-owned directory, with original units/assets retained for rollback.
  The first launch exposed a missing unchanged MQTT state module; the failed
  receipt was preserved, the sender stopped, and the verified baseline module
  added. The complete runtime import then passed as the sender identity before
  a corrected launch. Actual frame startup passed with one sender; Studio
  reports Excellent ingestion. Audience playback decoded1920x1080, advanced
  normally and offered working spherical pan. YouTube's own diagnostics showed
  about2.6s live latency in Ultra-low mode. Original gentle AAC is unchanged;
  this run still needs human listening acceptance. Bounded automatic restarts
  and holding cards are installed, but no deliberate live fault was induced.
  Sender expiry remains unchanged. This restores the lamp baseline only;
  no additional eleven-item closure is claimed.
- Alex has selected the main CheerLights MQTT broker instead of the planned
  HTTP colour source. Hans's official HA bridge article confirms
  `mqtt.cheerlights.com`, RGB topic `cheerlightsRGB` and name topic `cheerlights`.
  The linked documented bridge is inbound-only; RGB is a hex string, not an
  RGB tuple. Use only the RGB topic for rendering to avoid timing differences
  between independently delivered colour/name messages. This source selection
  is not yet a deployed connection. The current grant names only the fixed
  HTTPS colour endpoint, so external MQTT access/bridge changes need explicit
  amended coverage; existing internal TLS and reader/writer ACLs stay intact.
  Official reference: https://cheerlights.com/home-assistant-mqtt-bridge/ .
- The separate1080p recovery entrypoint is now implemented and qualified as an
  actual CLI, not an injected test loader: four baseline images resize once,
  both holding arguments are required, and failure messages cannot disclose
  AV URLs. Nine new tests and35 combined stream tests pass. Its offline guest
  output decoded240frames with exact20Hz timing and unchanged original AAC;
  maxlag0.015s, memory peak153346048bytes, no swap/OOM/max events. Actual video
  startup and cgroup limits verified. Frozen room bundle remains unchanged.
  This offline result preceded the separately signed activation described above.
- Recovery activation and the missing outside-topic broker denial test now have
  a combined before/after security review and scoped approval proposal. The
  initial hardware-signing step failed; Alex subsequently signed successfully.
  Sender/relay changes are activated as described above. The temporary broker
  canary operation has not yet been executed; its final denial proof is open.
- The existing website lamp relay is restored. Its installed source still had
  the old trial cutoff, so restarting unchanged would immediately exit. Only
  that date was renewed to the already approved website expiry; source backup,
  owner/mode, the then-existing runtime3h, CPU10%, memory64MiB, credentials and security settings
  were preserved. Actual fresh HA/MQTT state was accepted by the signed Worker
  route, then external Brave showed the rendered room and tall-lamp live-on
  status with its control disabled. This proves current observation delivery,
  not a new physical transition or whole-room rollout. The separate signed
  lifetime correction above subsequently replaced the3h limit. No automatic renewal added.
- Recovery now has real constrained-guest PyAV evidence, not just fake codecs:
  240 decoded frames covering on/off/unknown/unavailable, exact video timing,
  continuous AAC timestamps and unchanged original AAC packet bytes, plus a
  separate160-frame simulated render-failure/recovery output with40 holding
  frames. Decoded reconnecting artwork matches the right reason. Maximum lag
  was0.015s; whole-unit memory peak169619456bytes, no swap/OOM/max events.
  First trial stopped on an incorrect fixture flush assertion; corrected v2
  and the original failure are both retained privately. Production writer,
  restart policy and YouTube were unchanged at that offline qualification.
  The later signed activation above restores the same event without changing
  its key, audience,360/Ultra-low settings or auto-start/stop controls.
- The actual PyAV sender completed a finite offline trial inside the constrained
  guest:320 decoded1920x1080 frames at20fps, eight lighting generations and751
  decoded original AAC frames. Maximum sender lag0.470s; encode cgroup CPU per
  video-second0.895783. CPU100%, memory512MiB and the2s lag guard remained;
  no network or credentials. Whole-trial memory peak536100864bytes includes
  loading/encoding/decoding, with zero memory-max/OOM events and zero swap;
  this is little measured headroom, not indefinite-run acceptance. Normal
  service affinity differs from the earlier single-core CLI test, so the
  outcome does not isolate a cause for that failure. Original assets used,
  not HC. This closes only the actual-writer finite-cycle test, not a numbered
  integration item, other scene contexts or HA-to-viewer acceptance. No sender
  restart, production source replacement or YouTube transmission. Private
  evidence: actual-pyav-20261211-execution.json.
- A separate complete HC9 motion pack now preserves all95855 decoded blocks
  across320 poses byte-for-byte, reducing payload760871819→536650122bytes
  (29.5%). Original assets and renderer sources remain unchanged. Two actual
  ordered native cycles compare640 original/candidate frame pairs exactly.
  Interleaved synchronous native CPU totals were14.3105s original versus13.9956s
  candidate (about2.2% lower), excluding encoding/pacing. This is not the earlier
  sample's14% decode-only saving applied to the full pipeline. Fresh candidate
  reference/paced/guest and live gates remain open; old receipts are not relabelled.
- A finite lossless packing probe on1001 active blocks from eight actual poses
  reduced compressed bytes8587252→6367836 (25.8%) with identical decoded
  coefficients. Interleaved decode-only CPU was0.01488s for the original versus
  0.01275–0.01277s for HC9. It used the existing authenticated OS LZ4 library;
  no new dependency, renderer/source/asset replacement or guest run occurred.
  These representative results do not prove whole-pack size, full-pipeline CPU,
  guest pacing or live acceptance. Keep the original pack unchanged.
- The native tall-lamp unknown/unavailable room-frame handoff now passes3840
  cases across all320 captured poses: maximum display error1, unchanged pixels
  outside the label region and immutable output. This supersedes the earlier
  two-pose handoff limit for that fixed captured context, not another fixture,
  small-lamp status, every room context or actual live delivery.
- A separate instrumented guest diagnostic completed320 frames/eight lighting
  generations, but used1.0489 CPU-seconds per video second with1.6738s maximum
  lag. It is not a sustainable one-CPU acceptance pass. Composition took12.6025s
  wall/5.1997s writer CPU; encoder writes1.5711s wall/0.3641s writer CPU. Writer
  scheduler waiting accumulated7.5191s, physical reads660586496bytes, and the
  unit recorded1.0999s I/O pressure. Peak cgroup memory was520265728bytes,
  zero swap/OOM/max-memory events. Timing/pressure intervals overlap; do not sum
  them as independent causes. Recorded contention and I/O do not prove the
  initial uninstrumented failure's cause. No guard, resource or live-source change.
- The first actual container-cgroup trial failed after91/320 frames at2.0367s
  lag, preserving the2s guard. All1325 staged file hashes matched beforehand.
  The nonroot test had the existing100%CPU/512MiB limits, empty capabilities,
  NoNewPrivileges and AF_UNIX-only networking. Whole-test cgroup peak was
  350814208bytes (334.6MiB), zero swap/OOM/max-memory events and zero CPU-quota
  throttling. Maximum frame composition wall time was0.4689s. This failure is
  retained: local success below does not establish guest pacing. I/O, scheduling
  and parent-container contention remain unclassified; do not blame a proven
  CPU/memory limit, relax the guard, deploy or repeat the unchanged trial.
  The failed partial run's CPU/16s figure is not a completed-cycle performance
  result. No YouTube connection or accepted-service restart was performed.
- A bounded operational check found the container and broker running, but the
  accepted sender failed (exit1) and the website relay inactive. The sender's
  recent journal contains lag-guard messages and its restart policy is still
  `no`. No sender restart, service mutation or new live acceptance is claimed.
  The improved local renderer below is not yet deployed to that service.
- The current-source renderer now passes all320 reference poses and a complete
  paced320-frame1080p/20fps encode/decode with the unchanged encoder, original
  AAC and2s lag guard. All eight lighting generations reached encoding. The
  finite one-CPU-affinity local trial used0.8240 CPU-seconds per video second;
  maximum lag was0.1720s and maximum request-to-write1.4045s. Observed process
  RSS sum was307040KiB, not a constrained cgroup measurement. This supersedes
  earlier pending current-source qualification statements, but does not prove
  sustained guest performance, all room contexts, live delivery or listener
  acceptance. The separate native unknown/unavailable tall-lamp room-frame
  check has started against all320 captured poses; its first actual frame
  passed. Its full-cycle result is not yet available. No live service changed.
- The new trial's751 AAC packet hashes now match the original gentle soundtrack
  in classified demux order: source0–563 then1–187. The source's initial1024-sample
  priming packet is omitted on the next loop; its boundary PTS interval is32ms.
  This is not exact raw cyclic order, inaudible-seam or listener acceptance.
- A separate real-Brave test now measures audio after the candidate browser
  volume gain, with a different downstream safety mute fixed at zero. Everyday
  and Christmas scores both pass0/25/50/100percent settings with measured
  signal ratios0/.25/.5/1. All seven served module hashes match, no CSP
  violations occurred, and the context/test server were closed. This qualifies
  the candidate control handler/gain path, not the frozen deployed page,
  listener loudness or YouTube volume. No live audio was changed.
- The cropped motion/lighting candidate has completed all320 reference poses
  (3840 comparisons, maximum display error1) and a finite320-frame,16-second
  local encode/decode trial. All eight lighting generations reached encoding.
  On one CPU, combined compositor/encoder cost was1.0548 CPU-seconds per video
  second, maximum lag1.9232s against the unchanged2s guard, and maximum
  request-to-write1.8969s. Finite completion is not sustainable one-CPU
  acceptance: there is no measured headroom. Sampled process RSS is not cgroup
  proof; original audio packet order, listener, guest and live gates remain.
  A separate seven-update lighting-preparation profile cost2.5869 CPU-seconds;
  accumulation and display mapping are measured hotspots, not an accepted fix.
- A local incremental-lighting correction now bypasses temporary multiplication
  for exact+1/-1 coefficient weights, preserving float64 accumulation and all
  block/transaction checks. Nine incremental and eleven motion/lighting tests
  pass. Paired actual seven-update runs preserve image and linear-buffer bytes
  and reduce preparation CPU about5.2% in the sample. This is not a measured
  whole-pipeline gain; previous complete-cycle receipts remain bound to their
  original source, and current-source pacing/guest/live acceptance stays open.
- A separate finite unpaced profile encoded/decoded320 ordered1080p/20fps frames
  with the existing encoder settings and gentle AAC. It used synchronous
  lighting updates and profiling instrumentation, so its CPU/wall totals are
  diagnostic, not pacing acceptance. Block reads, motion composition and decode
  are substantial costs. A geometry-budgeted larger-reader experiment preserved
  actual sampled pixels but produced inconclusive timings; it was removed and
  the preceding motion implementation restored exactly. No sender change.
- A subsequent local display-handoff correction now freezes each newly allocated
  motion frame and exports a read-only view instead of copying it into bytes.
  The owner is never reused. Twelve motion/lighting, ten room-adapter and eleven
  status-handoff tests pass, including retained output across updates/failure.
  Two interleaved320-pose native comparisons (640 pairs) preserve exact image
  hashes and a retained frame, saving about0.2 CPU-seconds per cycle in this
  sample. This excludes lighting preparation, encoding and pacing; complete
  current-source reference/paced/guest/live qualification remains open.
  A fresh source-bound reference run has now verified its first actual pose and
  is checking the remaining saved captures. It will proceed to one unchanged
  paced encode only after all3840 comparisons pass. No recapture, live change
  or completed qualification is claimed while that finite job is running.
- A separate read-only packet check on the preceding completed local trial
  confirms its first564 AAC packets match the original12-second audio in order.
  A naive whole-packet cyclic repeat first differs at the next loop boundary;
  AAC priming/demux treatment needs explicit classification. This is not exact
  cyclic-loop, musical seam or listener acceptance. No audio was changed.
  Follow-up classification matches all751 trial packets: the first pass uses
  all564 source packets, then the next starts at source packet1, omitting the
  initial packet marked Skip Samples1024. The boundary PTS interval is32ms
  rather than the ordinary roughly21ms. Source packet/order preservation under
  this demux policy is proved for this trial, not an inaudible join or an exact
  raw-packet cycle. No audio fix or live change was made.
- A diagnostic runtime stage now joins the complete native full-frame motion
  renderer to its current preprojection tall-lamp status background and the
  room-frame boundary. Eleven tests pass, including immutable output, label
  removal, pending workers, stale state and expiry during composition. Actual
  native handoff passes24 independent status references across two poses within
  one display level; pixels outside the label region remain exactly unchanged.
  Default production admission is refused and the original unknown-state guard
  stays unchanged. Full-cycle/context, small-lamp, encoding, cgroup and live
  qualification remain open; the additional frame copy/preparer are not yet
  accepted within sender resources. No service was changed or item closed.
  Immutable output now assembles unchanged byte views and the status region
  directly, removing a separate6.2MB mutable full-frame candidate. Both statuses
  remain byte-identical to independent copy-and-replace reconstruction, and all
 24 actual reference comparisons still pass. This is not a measured cgroup/CPU
  acceptance or an encoding result.
- The preprojection lamp-background cycle now has all320 captured poses and a
  complete native motion pack. All3840 pack comparisons against the compiled
  lighting responses pass within one display level. A separate raw-reference
  check also passes all3840 held-out cases across the320 poses, with maximum
  display error1 and exact graphics/native-capture provenance checks. This is
  not full-cycle projected-status, encoding, guest or live acceptance.
- A separate finite tall-lamp status batch now checks unknown/unavailable
  labels across all320 animation poses and twelve held-out lighting/status
  cases per pose. It reuses the completed background proof and two existing
  status captures. Its first six poses, including new captures, passed actual
  native composition/projection comparisons. Seven private contract tests
  cover binding, partial results, false completion, changed receipts and
  cancellation-before-launch. Exact-source checkpointing and an exclusive lock
  prevent duplicate work; failures stop instead of blind retry. The full batch
  has now completed320 poses and3840 projected status comparisons. Small-lamp
  status, other contexts, full-cycle room-frame handoff, encoding and live
  delivery remain unproved; this does not extend the two-pose handoff evidence.
- The cropped full-room reference qualification was interrupted after79 saved
  poses. Reconciliation found no surviving matching worker; its original
  failure is preserved privately. Explicit resume retained the exact source
  bindings and completed prefix, and verified new pose80 without repeating the
  earlier comparisons. The signal's origin remains unknown. Reference checking
  and finite paced encoding subsequently completed as described above; sustained
  target-resource acceptance remains open. Do not restart these completed jobs.
- Alex confirmed the six previously identified HA weather/daylight/heating/
  temperature/A1 Mini/H2C source bindings. The private publisher candidate now
  has eight confirmed HA bindings including the existing two lamps, plus seven
  manual helper channels. Ceiling and bench stay unbound/unknown. The running
  HA server accepted its trigger/condition/action blocks and rendered all17
  typed payloads successfully. Missing printer progress is not fabricated.
  No configuration write, MQTT send, physical command or publisher installation
  occurred. Complete configuration/install, broker/relay and viewer gates remain.
- Seasonal music is now connected in the room page's source through
  `room-music-controls.js`. It prepares the shared original score on its worker
  before enabling Play, preserving the direct user-gesture audio start. Fresh
  Christmas-on selects winter music; off/stale/unknown falls back to everyday
  music without autoplay, unpausing or changing volume. Capture mode creates no
  audio worker. Nineteen focused controls/runtime/preparation tests pass. Both
  local server and protected Worker source allowlist the four worker modules;
  all nine Worker tests pass with authentication/read-only gates preserved.
  An in-memory scene bundle build passes and the frozen served bundle remains
  unchanged. A private external-Brave fixture now proves real worker preparation,
  user-gesture Web Audio start, Christmas/everyday switching, stale fallback,
  pause/mute preservation and disposal under the unchanged Worker CSP. A
  pre-master analyser observed nonzero signal with speaker volume fixed at0;
  no policy violations occurred. The actual room page then passed worker
  preparation, Christmas selector→score changes and paused-mode switching in
  Brave under the same policy, with volume0 and no captured page errors. Its
  separate private candidate bundle/legal bytes are retained; the frozen capture
  bundle was untouched. Both temporary servers stopped and the room test tab
  closed. Listener, protected-route/HA and YouTube seasonal acceptance remain
  open; YouTube's accepted music is unchanged.
- Status labels now use a parameterized native background at one frozen pose,
  not a captured background pasted into every lighting state. Forty actual cube
  captures reuse the existing28-term lamp/RGB design; its compiled response
  loads through the unchanged native loader. All12 held-out background cases
  stay within one displayed level. Twelve additional independent GPU status
  references verify native background → label → projection → display, also
  within one level with no pixels beyond1. Thirteen native component and three
  exporter tests pass. Other animation phases, full contexts and live delivery
  remain unqualified; the live adapter still refuses unsupported status states.
- The native status projection mismatch is resolved in all six sampled cases:
  an independent synthetic one-hot grid measures actual backend sampling
  weights, with no fitting to room colours. The native compositor/projector
  then matches every displayed pixel of the captured label region exactly.
  Nine native component and six instrumentation tests pass. Current-state cube
  background integration, broader context/cycle and actual guest/viewer delivery
  still remain; the live adapter guard and sender are unchanged.
- The new diagnostic native cube-status component now reconstructs both lamp
  labels exactly before spherical projection in all six sampled cases. Five
  component tests pass; actual native handoff also proves immutable output and
  exact label removal against the current background. Five instrumentation
  tests pass. Earlier analytic projection trials showed an untouched cube reference with
  the same small sampler mismatch as the composed cube. A tested8-bit fractional
  filter improving some cases but not passing all comparisons. The measured-grid
  result above supersedes that sampler failure, not the remaining production
  admission or live adapter change; whole-cycle/context/runtime gates stay open.
- Separate lamp-status colour/coverage export is now available as an isolated
  diagnostic without rebuilding the live bundle. Instrumentation preserves an
  actual complete off capture byte-for-byte; an absent label exports fully
  transparent. Four focused instrumentation tests pass. However, composing
  projected colour/coverage with the projected background still differs by up
  to2/255 at a few edge pixels in all three tested contexts. Float32 region
  captures retain that mismatch, ruling out half-float export as its sole cause.
  The label layer itself is byte-identical across those contexts. This narrows
  the remaining coverage/projection issue but is not full-context/native-sender
  qualification. No production status guard was removed or stream interrupted.
- Tall-lamp unknown/unavailable artwork passes exact native reconstruction in
  three separately captured contexts: baseline, other lamps lit/active RGB, and
  a later animation pose. Each patch restores its own context exactly and label
  removal restores off. Four exporter and six checker tests pass. However,
  transplanting the baseline patch fails: all3,235 label pixels' deltas change
  with lighting and39 with the tested later pose. It predicts negative light in
  both cases; production guards correctly forbid reuse. These are diagnostic
  patches, not a general status atlas. Keep the runtime unknown-state guard;
  current-background status composition and full context coverage remain open.
  No live sender changes or additional numbered closures.
- The prepared native motion renderer now connects to the full-room frame-source
  API with exact scene/context checks, current-generation lighting and no
  writer-side preparation wait. Ten component tests pass. One actual1080p
  fixture phase through the native loader/preparer/adapter/frame source exactly
  matches the standalone compositor; a printer-unavailable context selects
  holding rather than the printing fixture. The worker stopped cleanly and no
  encoder/network operation occurred. Full unknown-lamp artwork and complete
  context coverage remain missing; this is not a deployed/full-room renderer
  or a new numbered closure.
- A finite read-only HA source check found usable weather, daylight, heating
  action and room-temperature observations; both requested printers' status and
  progress entities report unavailable. Replaying those saved values through
  the unchanged publisher templates and render plan preserves unavailable
  printers with no progress/motion, and distinguishes enabled-but-idle heating
  from active heat demand. Both weather candidates reduce to cloud in this
  observation. No physical bindings were adopted, publisher installed or
  household commands sent. This is source/semantic evidence, not live-room
  delivery; no additional numbered closure.
- All320 animation poses are now packed; the existing workload has moved to
  exact-source reference comparisons. Its dependent local encoding trial still
  waits for those comparisons. This is packing completion, not renderer or
  YouTube acceptance.
- A read-only native-output verifier is prepared for the existing12second
  PyAV recovery trial:240 decoded1080p/20Hz frames, continuous nonzero mono48kHz
  AAC, original packet-byte preservation and expected state counts. Five pure
  contract tests pass, but its actual codec path has not run. Alex has not
  approved the proposed stream interruption; no stop, restart or second guest
  encoder was performed. No numbered item is closed.
- Spherical projection exposed split messages in the original four-panel
  holding cards. The source now repeats eight narrower cards, including seam
  halves. Three focused tests pass, including pixel-identical45degree repeats.
  Local rectilinear views at0/22.5/45degrees show readable complete cards and
  visible Hans credit. Both revised PNGs pass actual guest PyAV11 image decoding
  and wrong-size rejection as UID999; the live sender remained unchanged. These
  assets are not installed; video/recovery/YouTube acceptance remains open.
- A finite local full-cycle encoding trial is now queued behind the existing
  pack/reference workload. It waits once on that process's kernel exit handle,
  then requires complete exact-source receipts for all320 phases before running
  the existing one-CPU paced diagnostic with eight light/colour generations and
  original project AAC. It cannot publish, operate HA, touch the guest sender or
  restart capture. Startup reached the reference-dependency wait; encoding and
  acceptance have not occurred. No numbered item is closed.
- The sender candidate now takes explicit encoder dimensions, including the
  approved 1920×1080 target, without changing its historical defaults or the
  running service. All thirteen fake-codec writer tests pass. A separate finite
  check decoded both actual holding PNGs with guest PyAV11 as UID999, converted
  them to yuv420p and rejected wrong-size cards/room-image fixtures. No encoder
  or network destination opened; the live sender remained unchanged. This is
  real image-decoder evidence, not actual video encode/decode or live recovery
  acceptance. No numbered item is closed.
- Alex's chair preference is implemented in source: hidden by default, with a
  local Show chair control that refreshes cached shadows and never writes HA.
  Two focused tests and an in-memory bundle build pass. The frozen bundle and
  baked live assets remain unchanged, so the chair is not yet hidden on air.
  The mobile stream-invitation page is recorded as deferred work in the plan.
- The writer now has an explicit full-room frame-source API, separate from the
  legacy lamp selector. A new adapter preserves all eighteen typed channels,
  removes expired values, distinguishes partial unavailable data from whole-feed
  loss and rechecks expiry after rendering. The same writer retains one output
  and original AAC scheduling, with post-composition deadline/lag checks. Twelve
  adapter tests and eleven fake-codec writer tests pass. This remains an
  undeployed source connection, not a qualified full-room renderer, actual PyAV
  encode or live RoomSubscriber deployment. No numbered item is closed.
- Recovery additions are source candidates only: two original spherical holding
  cards, unknown/unavailable and render-failure frame selection, and an opt-in
  bounded systemd restart drop-in with a fail-closed deadline guard. Two Node
  card tests and thirteen Python selection/restart tests pass. No recovery
  candidate has been deployed on the encoder. Separate non-streaming services
  now prove the actual guest systemd three-start limit, expired-deadline skip
  and normal-exit behaviour; the original sender process stayed unchanged.
  Both holding PNGs were rendered and visually checked as flat images.
  Actual PyAV encode/decode, guest resource and
  viewer/listener acceptance remain open; the workstation's Python environments
  do not currently provide PyAV. The existing sender stays unchanged.
- After the recovery and permanent-publisher source changes, the integrated
  suites passed109 Node and152 Python tests without rebuilding the frozen room
  capture. Seven additional writer-loop tests then passed with fake codecs:
  selection loss/recovery, packet timestamp progression, one output, opt-in
  behaviour, fatal mux/lag failures and deadline/halt handling. These exercise
  the actual Python writer loop but do not prove real PyAV encoding, decoding,
  pacing or YouTube recovery. No additional numbered item is closed.
- The permanent legacy lamp backend is now installed under a separately signed
  lifecycle amendment: HA publication has no calendar cutoff; the broker has
  boot startup, firewall ordering and failure recovery; the container has boot
  startup and no trial shutdown. A root-only host issuer renewed the server
  certificate and has a daily renewal timer. Existing network/ACL/resource
  restrictions remain unchanged. Supported HA configuration validation and real
  fresh TLS MQTT delivery through the accepted subscriber passed; the unchanged
  running encoder logged on. Five real-OpenSSL/fake-transport issuer tests pass.
  This is not reboot, full-room or audience acceptance. See
  `publisher-lifecycle.md`. The website and sender retain separate cutoffs,
  and the full-room publisher is still an uninstalled candidate. No additional
  full integration item is closed by the lamp-only repair.
- The published source snapshot passed107 Node tests and133 Python tests. The
  affected8 Access tests passed again after replacing a reference-photo filename
  in a denial-test URL with a generic name. An isolated production bundle build
  also passes without touching the frozen capture bundle. These are source
  checks, not full-room live acceptance. Alex approved saving this checkpoint
  and testing the previously accepted lamp-only YouTube baseline separately
  while the full integration remains unfinished. Event setup and baseline
  frame/RTMPS startup now pass after an explicitly approved runtime destination
  repair. Alex subsequently confirmed Go live; the existing unlisted baseline
  is now broadcasting. Studio reports LIVE/Excellent, and the actual audience
  page plays the room with spherical-video controls. End-to-end state latency,
  interactive panning and human heard-audio acceptance remain open. This is
  still the lamp-only baseline, not the completed whole-room integration.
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
  originally two confirmed light bindings, seven manual helpers and eight
  explicitly unknown unbound channels. After Alex confirmed six additional
  sources, the new private candidate has eight confirmed HA bindings, seven
  helpers and only the two unconfirmed lights unbound. The running HA server
  accepted the updated blocks and rendered all17 typed payloads. Both passes
  made zero configuration writes, physical calls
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
  capture subsequently resumed normally and the finite native-GPU workload
  completed all320 catalogue poses. No recapture was needed. This proves
  capture completion, not SIGKILL recovery, encoding or live delivery.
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
- Alex requested seasonal ambient music in Christmas mode. An original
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
  listener acceptance remain unproved. The source now connects it to the room's
  validated Christmas observation/preview state, but it is not in the frozen
  served bundle, deployed to HA-backed viewers or selected by YouTube. No served scene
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
