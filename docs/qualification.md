# Test the video before the exhaustive sweep

Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.

For the next qualification, use this order. Do not edit a running application's
pinned files or recapture unchanged qualified work to adopt the new sequence.

1. **Preflight:** verify live authority/source/tools and check generated bundle,
   music, artwork, available disk and every input before starting capture.
2. **Short real video:** run `scripts/smoke-room-video.py` with candidate native
   renderer, prepared player and actual accepted PCM playlists. Fully decode the
   default12second1080p H264/stereo AAC clip. Check every frame/state, produced
   PCM clock, moving timer, black/frozen video, sound in both channels and AV
   ordering. A valid header or process exit alone is insufficient.
3. **Targeted cases:** capture/compare phases0,1,79,80,159,160,239,240,318,319
   (wrap and either side of quarter-cycle boundaries), plus track-change,
   lighting-update and worst screen-angle cases. Use existing source-bound
   exporters/comparators and unchanged numerical bounds. These are sentinels,
   not a mathematical replacement for the complete numerical sweep.
4. **Full proof:** only after1–3 pass, all320 poses and all required lighting
   cases. Prefer one cached job per pose; retain existing partial-capture resume.
5. **Final video:** actual combined writer/decode/media checks against the fully
   qualified candidate, required review/CI, then separately authorised delivery.

## Short video

Inside the authorised finite supervisor, with pinned Python/PyAV, invoke:

```text
python scripts/smoke-room-video.py --output /absolute/new-job-directory --seconds 12 --
  --room-config /private/runtime.json --native-executable /absolute/native-binary
  --width 1920 --height 1080
  --media /private/accepted.wav
  --holding-frame /private/holding.png --unavailable-frame /private/unavailable.png
  --everyday-playlist /private/everyday --christmas-playlist /private/christmas
```

The output directory must already exist and have no smoke outputs. Passing
requires the music monitor to be selected and actual prepared-player region
rendering on every frame, including frame zero after PCM-backed startup.
The helper supplies1080p dimensions when omitted and rejects other dimensions.
Success produces `smoke.flv` and `smoke.json`. Inspect/listen to the actual clip when
changing visuals/audio. No network target or runtime admission/lag/expiry guard
is changed. A failure retains evidence and cannot produce a success receipt.

The native loader still requires qualified assets. Before a changed scene's full
proof exists, use a **previously qualified integration baseline** to exercise
new renderer/player/encoder code early. Bind and label its actual scene/assets;
never claim it proves the changed scene. New-scene preflight/targeted capture,
full proof and final video remain separate. If no valid baseline exists, report
that dependency; never fabricate a full-cycle manifest or relax a loader guard.

## Ordered execution and per-job reuse

`scripts/qualify-room.py` enforces all five stages and their required case
selection, stops at first failure, and reuses only content-bound results.

```text
python scripts/qualify-room.py --plan /private/candidate-plan.json
  --cache /private/qualification-cache --deadline AUTHORIZED_UNIX_DEADLINE
```

The private plan is executable configuration, **not authority**. Verify live
scope first; keep the outer signed systemd cgroup/deadline and existing native
and browser guards. The deadline must fit the grant including teardown. No
watcher, retry, renewal, deployment, power or security change is created.

Schema1 has exactly `schema` and `jobs`. Each job has exactly:

| Field | Meaning |
| --- | --- |
| `id`, `stage` | Unique name; preflight/smoke/targeted/exhaustive/final |
| `argv`, `cwd` | Absolute executable/cwd; argv without shell expansion |
| `env` | Complete explicit environment; no inherited credentials |
| `inputs` | Absolute regular files in the actual dependency closure |
| `needs` | Earlier jobs whose output data this job consumes |
| `outputs` | Required regular files relative to the new job directory |
| `cases` | Covered cases: `phase:0` etc.; `track-change`, `lighting-update`, `screen-angle` |
| `timeout_seconds` | Existing workload-specific finite bound, capped by deadline |

`{output}` expands to the new job directory. For a declared dependency,
`{need:JOB:relative-output}` expands to its verified output. Commands must execute
the real exporters/comparators/validators, fail on failed evidence, and write
the listed outputs: case names are declarations, not proof. Configure the smoke
job with the short-video helper and require both `smoke.flv` and `smoke.json`.
Keep private plans/assets outside public source.

Fingerprint actual transitive source/import/assets, schemas, scenarios, native
binary, interpreter/tool binaries, package locks and installed library identities
where locks do not prove installed versions. Unknown impact means invalidate.
Keep closures separate for room numerical proof, monitor-light proof,
player/artwork/audio and writer/decode. Smoke uses all integration inputs; final
writer consumes both proof outputs and all playback inputs. A player-title or
encoder-only repair need not invalidate unrelated room-rendering proof.

Ordering is not invalidation: room proof runs after smoke passes, but should not
list smoke in `needs` unless it consumes smoke data. Changed scene/native/
validator invalidates affected proof and consumers. Exact final source/review
bindings are always revalidated; component reuse is not a new source review.

Each receipt binds argv, inputs, environment, runner and dependency-output hashes.
A hit rehashes every required output. Missing/corrupt outputs are not accepted
or overwritten; a new attempt gets another directory and preserves the original.
Inputs are rechecked before publishing success. Keep candidates immutable during
execution. These local cache receipts are not signatures or authority evidence.

For the next run prepare this five-stage plan **before** launching capture. Do
not copy the old long-first private application ordering. Existing comparators,
error bounds, source/context gates, all320 poses, review/CI and final
encode/decode acceptance remain mandatory. Existing running applications are
unchanged by this source addition.
