# Stream interruption fallback

Requested by Alex: keep the current event available for reconnection and provide
a calm holding visual with the accepted original gentle music.

## Source candidate, not deployed

The optional twin sender accepts `--holding-frame` and `--unavailable-frame`
together. Both are preloaded and checked at the active encoder dimensions before
opening the output. The offline `scripts/render-holding-panorama.mjs` generates
original PNG cards in either `reconnecting` or `unavailable` mode; repeat the
message at eight longitudes for spherical viewing, including the forward view
and a wrapped seam card. Pass the correct dimensions
for the chosen sender. No fonts, images or music are downloaded.

The source sender now accepts explicit `--width 1920 --height 1080` for the
qualified 1080p target. Its historical 2560×1440 defaults remain unchanged;
deployment must select the approved dimensions explicitly. All four room images,
both holding images and any whole-room provider output must match the selected
size. Odd, non-integer or out-of-bounds dimensions fail before opening an output.
This source change does not alter the currently running sender.

For the existing2560×1440 baseline captures, the separate
`scripts/guest/stream-recovery-1080.py` entrypoint loads all four compositions
and resizes each once to1920×1080 YUV420P. It requires both holding-image options
and rejects other source/output dimensions. Place it beside the reviewed
`stream-twin.py` and `holding_frame.py`; it neither installs nor starts a service.
It preserves the shared writer's credentials, pacing, AAC and fatal lag checks.

Its actual CLI has passed a finite constrained-guest test:240 decoded1080p
frames, exact20Hz timestamps, all four observed states, continuous nonzero AAC
and original AAC packet bytes. Max lag0.015s; whole-unit memory peak153346048
bytes, no swap/OOM/max-memory events. Nine entrypoint tests and35 combined
stream tests pass. A separate actual-writer fixture also proved40 reconnecting
frames during a simulated render failure and return to normal room output.
These are offline checks, not installed recovery or YouTube/listener acceptance.

A local rectilinear projection exposed split messages at headings halfway
between the original four panels. The revised eight-card layout bounds each
panel to26.1degrees, so an equatorial72degree horizontal view contains at least
one complete panel at any heading. This does not promise visibility when looking
at the poles or zoomed into a narrower field of view; actual YouTube viewer and
video-encoding acceptance remain required.

Snapshot failure, malformed state, unknown and unavailable observations select
the room-status-unavailable card. A frame-selection/render-callback failure
selects the reconnecting card. Valid observed on/off frames resume automatically
on the next video frame. The writer, timestamps and existing original AAC loop
continue; no second encoder, credential or RTMPS publisher is started.

This does not catch encoder/mux/RTMPS failures or defeat the two-second lag guard.
The current lamp baseline uses preloaded frames, not a separately running room
renderer. Its new selector supports render-callback failure; the full moving
renderer still needs explicit integration and resource qualification. Initial
asset corruption remains a startup failure, not a hidden successful broadcast.
Do not use this wrapper to synchronously retry a blocked or expensive renderer.

The container or internet failing still interrupts YouTube. An independent
fallback sender would need a separate approved architecture and single-publisher
handover. Turning auto-stop off permits reconnecting; YouTube may still end an
event, so indefinite event survival is not guaranteed. Keep the agreed sender
shutdown. A separately reviewed lifecycle amendment made the lamp/MQTT backend
permanent; that does not remove the YouTube sender's deadline or permit a retry
beyond it. See `publisher-lifecycle.md`.

## Acceptance before live use

The optional `scripts/guest/40-bounded-restart.conf` is a separate, undeployed
source candidate. It uses systemd's existing service, not another supervisor:
retry failures after5seconds, with at most3starts in5minutes. Reaching the limit
leaves the service failed for explicit diagnosis; it does not schedule another
unattended retry later. Normal exits and deliberate stops do not restart.
Its ExecCondition companion `stream-restart-guard.py` refuses a missing,
malformed, timezone-naive or expired STOP_AT. Keep the sender's own deadline,
external stop timer, lag guard, limits and encrypted key. Container/backend
lifecycle is separate and follows its own approved deployment settings.
Deploy both files together only under applicable approval; do not restart the
healthy sender just to install this candidate. This does not replenish an empty
firewall destination set, fix expired certificates or resurrect an ended event.

Test state loss, malformed input, render failure and recovery; finite actual
encoding/decoding with continuous AAC and video timestamps; paced performance
under the existing guest limits; visual readability using YouTube360; and human
audio acceptance. Preserve TLS verification, secret confinement and stop controls.

For the existing twelve-second `stream-twin.py --test-output` branch, use the
explicit1080p dimensions and both candidate holding images. This produces the
four lamp states for three seconds each, without MQTT or a network destination.
`scripts/check-twin-recovery-output.py OUTPUT ORIGINAL_MEDIA ENCODER_REPORT`
is a source-only read-only verifier for that exact trial: fully decode240video
frames, check geometry and20Hz presentation times, decode nonzero mono48kHz AAC,
check timestamp continuity and compare AAC packet bytes with the original.
The report must come from the exact tested writer invocation; passing a supplied
report alone is not proof of which process produced the media. The verifier
has now passed against actual guest PyAV output from both the direct writer
and the new recovery entrypoint; its five contract tests remain separate.
The test does not inject a render failure or prove look-around, loop-seam or
human listening acceptance. Arrange any needed single-sender interruption under
its actual approval; do not run a second guest encoder beside the live sender.
Changing the qualified sender/assets requires its applicable review and signed
deployment coverage; this source addition does not change the live service.

## Actual systemd component check — 10 December 2026

An additional finite image-loader check used the container's actual PyAV11 as
UID999: both 1920×1080 holding PNGs decode and convert to yuv420p, and wrong-size
cards and synthetic room-image fixtures are rejected. The active sender process
stayed unchanged; no encoder or network destination was opened. This does not
prove video encoding/decoding, pacing, spherical readability or audience audio.

Separate non-streaming fixture services exercised the exact restart guard in
the existing container with three starts per five minutes and five-second
backoff. A deliberately failing workload started exactly three times, then
remained failed with an actual journal rate-limit event. An expired deadline
skipped the workload entirely with zero restarts. A normal exit started once.
The original YouTube sender process remained unchanged; no second encoder ran.
These are component results, not installation of restart behaviour on the sender.

Two initial harness assertions were wrong about systemd's reporting: this guest
kept Result=exit-code after hitting the start limit, and systemd-run returned
nonzero for an ExecCondition skip. The actual counter, service state and journal
proved the intended behaviour. Those completed cases were reconciled and reused,
not relaunched. Wrapper return codes alone are not workload acceptance.

Both original1920x1080 holding PNGs were rendered and visually inspected. Their
four repeated messages and visible Hans credit are readable in the flat images.
That does not establish decoded spherical-video readability, audio continuity,
real PyAV performance or recovery seen by a YouTube viewer. Those gates remain
open; the healthy preview has not been interrupted to run another encoder.

## Whole-room writer connection — source candidate

`scripts/guest/room_frame_source.py` accepts the typed full-room snapshot and a
prepared renderer callback with `(snapshot, epoch_milliseconds, video_seconds)`.
It passes every fresh approved channel, rather than reducing the room to one
lamp. Partial unknown/unavailable data stays in the room model. Expired records
and their extra fields are removed before rendering; an empty/disconnected or
invalid feed selects the unavailable image. A renderer exception, missing asset
context or wrong-sized RGB result selects the holding image. Valid frames recover
on the next call. Expiry is checked again after rendering, without retrying work
on the writer path. Renderer buffers must remain stable until the writer has
copied them; this is a trusted-module ownership contract, not thread isolation.

The existing `encode_twin` Python API has an explicit `frame_source=` mode. Pass
`assets=None` and `snapshot=None`; mixing legacy selection or holding-file options
is rejected. The adapter owns its holding images; the writer still owns exactly
one output, original AAC packets and frame timestamps. The legacy path uses
x264 `superfast`; whole-room `frame_source` uses `ultrafast`. Format, bitrate/VBV,
keyframes and TLS settings are unchanged. It validates resulting dimensions,
and rechecks the deadline, explicit
halt and two-second lag guard after composition before encoding a frame.

Twelve adapter tests and eleven actual-writer-loop tests pass. They include the
real RoomState receiver, all eighteen channels, partial unavailable devices,
expired progress removal, recovery, post-render expiry/deadline/lag checks and
the existing audio/video timestamp schedule. Codec and IO objects in the writer
tests are fake: this does not prove real encoding, performance or playback.
The first new fixtures used noncanonical timestamps and were corrected; the
wire contract was not relaxed to accept them.

This API is not a new running sender. A qualified whole-room renderer and full
asset catalogue still have to be supplied and tested, then wired to the actual
RoomSubscriber in a reviewed deployment. The existing CLI/baseline is unchanged;
no fixture can be treated as production assets or a successful full-room stream.

Seven writer-loop regression tests use fake codec/IO objects to exercise the
actual Python loop: observation loss, selection failure and recovery keep one
output and continuing audio/video packet timestamps. Opt-in remains explicit;
mux failures and the lag guard stay fatal, and deadline/halt stop frames. These
are not real PyAV encode/decode or resource/playback evidence.

The Ultra-low wrapper imports the frozen qualified baseline directory. Any
future deployment must stage the selected matching `stream-twin.py` and its
`holding_frame.py` companion in that same module search path, plus both images;
editing the repository alone does not update that frozen runtime. Do not mix a
new script with missing modules or silently overwrite the accepted baseline.

GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk:
https://cheerlights.com/live/
