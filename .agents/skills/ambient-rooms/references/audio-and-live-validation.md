# Audio choices and live-stream acceptance

SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/

## Audio should fit the room

Default to gentle original music or silence. A request to try a genre is not a
precise loudness, tempo or intensity specification. For metal in particular,
fast double-kick drums, hard distortion and continuous palm-muted riffs can be
much more aggressive than the listener intended. Offer a brief local preview
before replacing a pleasant active soundtrack. Change only after acceptance;
do not iterate intrusive genre experiments on an audience without agreement.

Use original procedural composition or independently verified broadcast rights.
An artist credit, purchase or streaming subscription does not grant YouTube
livestream rights. Never promise that a licensed/original track cannot receive
an automated copyright claim. A named commercial recording remains excluded
until its required permission is established.

The baseline provides soundtrack.mjs / public/room-score.js for a shared gentle
score and soundtrack-metal.mjs for an experimental original synth-metal score.
The latter is synthetic instrumentation, not a recorded guitar performance.
These are project assets, not installed by copying this skill.

For mode-dependent browser music, preserve explicit play/pause, volume and mute
across changes. A stale/unknown seasonal helper can fall back to the accepted
everyday score as a playback policy; do not describe that fallback as an observed
off state. Share the actual PCM/instrument renderer with the listening preview,
not an approximate second arrangement. Prepare a costly fixed score on a
dedicated worker before selecting it; do not stall the room's rendering thread
inside a state-change callback. Bound the worker request/reply, cancel/terminate
on failure or disposal, and keep at most a current and one fading track.

For a prepared multi-track broadcast source, retain the per-track duration
guard rather than loading the full playlist as one oversized loop. Keep both
source sample clocks advancing through the existing seasonal crossfade; do not
restart a tune or AAC encoder on each state acknowledgement. Require distinct,
fresh, verified read-only playlist handles, refuse clock divergence and close
them explicitly after writer shutdown/failure. Compare actual accepted samples
across track boundaries/wraps as well as synthetic rapid-switch cases. Source
mixing proof is not actual writer, monitor-clock, guest or audience acceptance.

For native sample-clock display metadata, use the video frame's explicit sample
position and refuse unrendered/future samples or history the source no longer
retains. Keep track boundaries integer-based and describe both sources during a
crossfade; never label a helper's new selection as the only audible score while
the previous score is fading. Browser fade captions must follow audio time, not
cleanup timers that can be delayed in background tabs. A native snapshot drawn
by the real player proves a component handoff, not insertion into the spherical
renderer, encoder synchronization or delivered viewer playback.

Before a native screen overlay, capture the same metadata through the actual
room material/depth/panorama path. Require the explicit music preset, a separate
source-bound candidate and the existing message-size limit. Reset missing
playback metadata to unavailable and compare before/after removal byte-for-byte;
do not retain a previous title through another capture. Preserve nonmusic presets.
Inspect the real monitor region and keep one-pose/lighting proof separate from
arbitrary scene occlusion, native texture projection and full-cycle acceptance.

Measure a monitor's colour response before implementing its native texture
sampler. Fixed black/RGB probes can test additive radiance; hold out white/grey
and compare both linear pixels and the actual display transform. Use the same
texture dimensions, colour space, screen material and projection. Restore maps
in a finally block and prove the ordinary capture is unchanged afterward.
Report residuals without attributing them to quantization or colour decoding
without further evidence. Solid-colour success does not prove mipmap filtering,
arbitrary artwork, changing occlusion or all lighting combinations.

If native texture colour differs from the renderer, measure its browser-canvas
transfer independently of room colours or player screenshots. Bind that strip
and actual texture PNG to the source/backend and compare a separate player
frame. Keep mipmap averaging in linear light and report byte-quantization effects
from evidence, not guesses. Qualify cube-to-sphere projection separately with
independent one-hot texels before combining it with a texture reconstruction.
Keep the native path diagnostic-only until room contexts, occlusion, audio-clock
updates, actual encoding and constrained guest delivery have their own proof.

When extracting a measured sampler for reuse, bind its source, graphics backend
and exact room/time context. Own the input tables and outputs, precompute fixed
bilinear coordinates, and reject changed context or invalid radiance instead of
clipping it. Compare the extracted implementation byte-for-byte with the
independent diagnostic on the existing source-bound player textures before
making more captures. Keep explicit fixture refusal: agreement with two textures
in one room context is not production admission or live playlist integration.
For the combined screen output, retain only the cube texels required by the
measured projection, apply texture radiance before HalfFloat storage, then
project. Compare the cropped implementation byte-for-byte with the independent
full-cube path and separately with the actual spherical reference. Bind the
black background to the response coordinates; do not retain the old artwork.
Use fixed synthetic profiles for additional captures and retain the original
baseline exactly. A new light/motion context with its own fitted background and
response proves that sampled reconstruction only, not reuse of one response
through changing lights. Report whether the actual visible screen footprint
changed: different room modes alone do not prove new occlusion coverage.

An opt-in frame-source adapter can carry playback through the existing writer
without changing its pacing or advancing audio. Convert its exact 20Hz video
phase to integer 48kHz sample position (2400 samples per frame), require that
sample to exist in the source's retained produced block, and refuse mismatched
metadata or a provider that advances the single audio clock. Test the actual
writer call order as well as adapter loops; codec doubles prove ordering, not
AAC encoding, updating artwork, guest pacing or delivered synchronization.

For this original player's static-EQ artwork, only the visible elapsed second,
selected track, status and outgoing crossfade title change the prepared text.
Prepare finite images with the same browser drawing code, and key them by exact
48kHz track frames and visible metadata. Refuse measured levels rather than
discarding them; a dynamic measured EQ needs its own layer. A native lookup must
verify the drawing-source/PNG hashes, own a single-image cache, reject unsafe
paths and return no artwork on a missing key, never the previous title.
Treat the tiny colour indicator as a declared dynamic region. Preserve original
browser PNGs and any small export variations; prepare a separate neutral base
with only that slot changed and prove all other pixels identical. Keep strict
loader checks and verify the full sphere after applying the current colour.
Exercise the actual accepted PCM clock across all selected tracks, wraps and
stale/recovered mode changes. Diagnostic everyday silence is not production
music acceptance. Synthetic HA timestamps must use integer wire milliseconds
and exact timestamp+90000 expiry; fractional PCM-clock milliseconds can produce
invalid records and unnoticed fallback. Fail the probe unless expected tracks
and transitions were actually covered, not merely because its loop completed.

When adding playback to RoomFrameSource, use an explicit render callback and the
same observation selection, holding/unavailable and post-render expiry checks.
Copy display metadata before giving it to a renderer, preserve all room channels,
and refuse an unconfigured callback or mismatched video/sample phase. Keep the
old non-playback path unchanged. Bind a diagnostic monitor overlay to the full
room context and exact animation phase, ignoring only wire freshness fields and
record ordering. Do not extend one captured phase over a cycle by wrapping its
key. Preserve nonmusic presets, release no old artwork on a lookup miss, and
compare complete RGB frames with unchanged pixels outside the monitor region.
A reference-backed whole-frame fixture is not the production motion renderer;
its success does not qualify state-dependent background preparation, continuous
encoding or the constrained guest.

Test rapid changes, same-state acknowledgements, paused/muted changes, stale
fallback, preparation failure, background-tab backlog and disposal during
resume. A real worker PCM round trip and mocked audio-graph tests do not prove
browser worker/CSP support, audible crossfades, loop joins or listener acceptance.
Keep the accepted room/broadcast path unchanged until those delivery checks pass.

When wiring async preparation into browser controls, prepare before enabling
Play so Web Audio resume still happens directly in the user's click handler.
Keep the latest mode and volume while preparation is pending, abort on page
disposal, dispose late results and show worker failures without stopping the
scene. Skip preparation entirely for offline scene captures. Allowlist the
worker's complete static module graph behind the same authentication and
read-only gates; do not broaden file serving or relax CSP to hide a missing
dependency. An in-memory bundle build can validate source without overwriting
a frozen bundle used by an active export. Source wiring is not deployed browser
playback or a change to the YouTube soundtrack.

A private, muted browser fixture can qualify the real production module graph
without replacing a frozen room bundle. Serve only the named modules under the
exact existing delivery CSP, with no inline-script or worker-policy exception.
Exercise initial preparation, genuine click-to-play, mode changes, stale fallback,
pause/resume and disposal in the explicitly selected browser. A real analyser
before a zero-volume master can prove signal generation without playing sound
aloud; keep that observation branch out of production. Record exact module/policy
hashes and label the result as muted graph verification, not listener approval,
musical crossfade/loop acceptance or deployed-page/broadcast acceptance. Close
the audio context and stop the exact temporary loopback server after the check.

Follow the isolated controls check with the actual room UI: its mode selector
must reach the music binding, preserve pause/mute and display the correct score.
Build a separate private candidate rather than overwrite any bundle used by an
active capture. Retain the exact tested bundle and generated legal notices. A
preview with an explicitly unavailable synthetic feed does not qualify live HA
state, a protected deployed route or the broadcast soundtrack.

Distinguish browser-local volume from YouTube player volume and sender audio.
Check which control and deployed version the listener means before changing a
path. A muted fixture or pre-master analyser proves neither slider attenuation
across its range nor audible output. Qualify gain changes after the controlled
gain stage, using a separate downstream safety mute for a silent diagnostic;
keep that instrumentation out of production and retain listener acceptance.

## Validate and preserve rollback

- Test deterministic PCM generation, intended duration/rate/channels, non-silent
  output, headroom and the loop seam. Check the encoded AAC too: encoding can
  introduce peak overshoot. Sample-peak checks are not a full true-peak or
  perceived-loudness measurement, and fading to zero does not prove a musical
  phrase joins naturally.
- Remux the unchanged video with new audio when changing music only. Verify
  identical video packet hashes, actual codecs/duration and complete decoding.
- Keep the known-good media separately. Transfer only the candidate, compare
  hashes on the destination and preserve credential confinement/non-root service
  settings. A media swap must not change the credential or firewall policy.
- Under live authorised scope, stop the sender, atomically select the verified
  candidate and restart once. Perform bounded startup/reconnection validation.
  Brief interruption and YouTube buffering are possible; automatic platform
  ending settings can affect recovery. Never assume a reconnect resumes an
  event which YouTube has already ended.
- On listener rejection, restore the known-good soundtrack promptly. Do not
  substitute another unsolicited experiment. Record the actual preference.

## Prove the audience result

Sender running, TCP established, Studio ingestion and audience playback are
different milestones. Check the exact event/channel and unlisted/360 settings,
then an actual viewer with moving playback time and usable look-around. Obtain
the required action-time confirmation before publishing Go live. Verify the
Hans credit is audience-facing, not merely present in source.

An unmuted player, AAC track or successfully decoded file is not proof of audible
music. Ask the human listener to confirm when no supported audio observation is
available. Distinguish that confirmation from the agent's own verification.

Highly compressible static scenes can produce very low bitrate even at large
frame dimensions. YouTube may warn despite successful playback. Record the
actual warning and current platform recommendation; do not hard-code a universal
bitrate or blame the uplink without evidence. More bitrate cannot recreate
missing source detail. Any proposed constrained/constant-bitrate re-encode must
be tested for ingest quality and its increased upload cost. Encode offline if
the lightweight guest should continue packet-copy delivery.

Keep agreed shutdown timers and expiry intact. An unlisted link can be forwarded
and watched by anyone who receives it; it is not private access control. Tell
the user what is live, what remains unverified and when the trial will stop.

## Interactive room broadcasts: latency and single-sender operation

For this project, Alex accepted1080p Ultra-low latency with360° look-around,
the existing HA lamp and gentle original music. Keep this as the preferred
YouTube configuration unless Alex chooses a different trade-off. Studio's
observed Ultra-low mode excludes1440p/4K: verify the current UI rather than
assuming360° itself is incompatible. The trial played at1920×1080, reported
about2.4s live latency and showed a real lamp change about3s after the request,
versus about6s previously. These finite observations are not guarantees.

Use one encoder. In the trial, an additional sender initially started cleanly,
but the original later tripped its two-second real-time lag guard. Short offline
tests and apparent spare resources did not qualify sustained concurrency.
Stop a comparison sender on interference; do not increase resources or remove
the guard to disguise backlog. Preserve/restore the original stream under its
actual authority and plan an explicit single-sender cutover for adoption.

Changing the latency mode of a live event needs a new event/link; ending the
old event cannot be undone. Cover the complete cutover and recovery upfront,
reuse a dedicated encrypted key when permitted and keep agreed shutdowns.
Do not treat the user's acceptance of faster playback as authority for24/7
operation, other household entities, public visibility or security changes.
See the project's docs/youtube-ultra-low.md for the retained decision and
qualification limits; private receipts and operational identifiers stay private.

## Holding cards must be checked through the sphere

A flat panorama is not evidence that a spherical message is readable. Project
the actual card into rectilinear views at a panel centre, halfway between
centres and across the longitude seam, at the intended viewing field of view.
Inspect text and the visible Hans credit. The initial four-panel card split its
message at a common forward heading; the revised baseline repeats eight narrow
cards, including both seam halves. At a72degree horizontal equatorial view,
45degree spacing and26.1degree-wide panels leave at least one complete card.
This does not cover looking at the poles or zooming into a narrower view.

Keep card dimensions explicit and equal to the selected encoder dimensions.
Validate the new asset bytes with the actual decoder; earlier decoding of an
older card is not evidence for a redesigned one. Distinguish PNG decoding,
local spherical projection, actual video encode/decode, guest pacing and
YouTube viewer acceptance. None alone proves the others. Do not deploy new
cards or restart a healthy sender merely because source tests pass.

Some mobile browsers display a raw360° panorama and explicitly require the
YouTube app. Changing our thumbnail cannot replace that playing video. A
separate invitation page can explain the limitation and link to the app/stream,
but it cannot guarantee opening the app or change YouTube's unsupported-player
behaviour. Treat such a page as separate work, not an already deployed fallback.

## Explain the current interface, not a remembered layout

Inspect the user's actual browser page before giving exact click instructions.
In one YouTube Studio layout, the selected key and Copy icon sit in the preview
header rather than under Stream settings. The overlapping-rectangles icon copies
the selected key; the circular arrow resets it. Other Copy buttons can instead
copy primary/backup ingestion URLs. Labels and positions can change.

Never reset/create a credential merely because the UI moved. Keep it concealed,
never inspect clipboard contents and never ask for it in chat. Start a masked
capture only when the user has located the right control and is ready. Respect
single-use approvals: reconcile ambiguous results through the supported
metadata-only route, preserve consumed receipts and obtain fresh coverage when
required. Never automatically replay a failed capture.
