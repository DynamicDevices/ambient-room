# Ambient Room playlist

SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/

## Adopted direction

Alex selected all twenty choices on 11 December 2026: “Great - I love all of
those - lock these in”. They are additional to the first three accepted
laid-back performances: **23 selected tracks/concepts in total**. This supersedes
the earlier rough 10–20-track target. Selecting a title/concept is not listening
acceptance of an arrangement that has not been made.

Chill, ambient, cool and gently jazzy; occasionally a little more upbeat.
MIDI is a subtle texture, not a sharp/pointed sound. Use rounded electric piano,
restrained synths, warm extended chords and light swing where appropriate.
Keep the room understated: the music and visual details should reward gradual
discovery rather than demand attention.

The replaceable retro player preset belongs on the **soldering-desk monitor**.
Show the playlist and highlight the tune actually playing from the audio clock.
Use a restrained graphic EQ; moving levels must derive from actual audio.
No arbitrary web embeds, private screen mirroring or invented live telemetry.

## Selected repertoire

Numbers 1–20 below retain the exact numbering Alex selected. The accepted first
three are separate, so those selection numbers do not shift.

### First three: laid-back arrangements accepted, cleaner polish requested

- Jingle Bells — rounded electric piano, light swing; 70 BPM review.
- Deck the Halls — mellow electric piano and jazz harmony; 78 BPM review.
- Silent Night — spacious, warm electric piano; 58 BPM review.

Alex: “I think they could be a bit cleaner but they are good - lock them in”.
Retain the accepted melodic/harmonic direction; a materially changed mix or
performance still needs listening review. The earlier bright MIDI sketches
and subtle standalone winter score were not accepted as these performances.

A private three-track sequence now preserves those exact reviewed PCM samples
unchanged. `scripts/room-playlist.mjs` verifies each reviewed WAV hash and makes
a new WAV plus sample-exact track metadata; four tests pass. Actual output:
8,801,793 mono frames at48kHz (183.3706875s), no clipped samples, no sample-value
jump at any join including wrap. Each real segment's PCM hash and the player's
track choices at all boundaries were checked. No crossfade, new mix or gain
change. These checks do not prove a natural musical join or listening acceptance.

An AAC candidate fully decodes, but its decoded output includes511 padding
frames beyond the PCM master, and its reported duration rounds up15 frames.
Account for AAC priming/padding explicitly before using it as a repeating,
clock-linked source; do not silently treat it as sample-identical/gapless.
Neither this sequence nor its AAC candidate is wired into the room or stream.

A separate candidate `scripts/guest/room_playlist_audio.py` now reads the
prepared PCM in1024-sample blocks for the existing continuous-AAC writer
interface, instead of repeating an encoded AAC file. It retains the existing
1–120s bound per track and never loads the entire playlist into RAM. Exact
sample-position metadata is available for frame-linked player artwork. Four
Python tests pass, including multiple wraps, changed/corrupt assets, exact
boundaries and close behaviour; the existing seasonal loop guard is unchanged.

An actual three-cycle run fed this source to one FFmpeg AAC encoder: all three
PCM cycle hashes matched the master,26,405,379 input samples,25,788 monotonically
spaced packets and no timestamp gaps. Full decode succeeded with sample peak
-12.840399dB. At48kHz movie timescale the file duration is exactly26,405,379
samples. Decoding still produces509 trailing padding samples at the final file
end, not a new AAC encoder/priming boundary at each internal playlist wrap.
This verifies the local PCM/continuous-encoder approach; it does not qualify
the actual PyAV sender, seasonal switching, video/audio sync, container resources,
listening or YouTube. Keep finite-file trailing padding distinct from the
continuous-stream path; do not loop this diagnostic AAC artifact as a substitute.

The existing seasonal PCM source now also accepts fresh, verified file-backed
playlists. Both inputs advance continuously through its unchanged one-second
crossfade, including while inaudible. Same-state updates do not reset position;
stale/missing Christmas observations select the everyday fallback without
renewing the observation. Duplicate, already-used, closed or diverged playlist
handles fail instead of silently restarting. The caller closes file-backed
sources after stopping the writer. Fourteen combined audio tests pass, covering
exact synthetic samples through wraps and rapid mode reversals. An actual
accepted-three run compared 17,750,016 samples (369.792s) against independently
read WAV samples and expected gains: all tracks, two wraps and expired-helper
fallback matched exactly. No audio was played aloud. This is still an optional
source: no live entrypoint selects it, and monitor-clock, actual PyAV/cgroup,
listening and live-delivery acceptance remain open.

Sample-clock display handoff is now available from the native seasonal source:
`playback(sample_position)` accepts only a sample in the last rendered block.
It uses integer sample offsets for exact track boundaries, reports both gains
during a fade and selects the dominant score at the actual midpoint. It reports
produced PCM, not network delivery or listener output. Missing measurements leave
EQ levels unset. A real accepted-three snapshot at sample2,709,943 was drawn by
the actual JavaScript player artwork: Deck the Halls selected at0:00, all three
tracks listed and Hans credited. This proves metadata-to-artwork compatibility,
not integration of those pixels into the spherical video or production sender.
Fifteen Python audio tests and28 browser audio/player/control tests pass.

The browser's existing score player also labels crossfades using actual audio
time, naming the other score while both sources overlap. Delayed cleanup timers
cannot extend that caption beyond the scheduled fade. The browser seasonal
selection still uses the older winter score, not the accepted three-tune native
playlist. Its everyday selection now prepares **After the Workbench**, the
accepted original stereo recording, through a bounded worker before enabling
Play. The WAV is kept unchanged: 48kHz PCM16 stereo, 2,656,000 frames,
SHA-256 `9736d2f2b7be6554150bb73110975cfecdefb2c19f5e118d8598cb9ada1949e4`.
No external samples, recordings or protected-song melody were used. The WAV is
the uncompressed recording source, licensed GPL-3.0-or-later with this project.

Preparation checks the exact length, format and digest, rejects failed or changed
downloads, and terminates its worker on success, error, cancellation or timeout.
Playback preserves both channels and the accepted gain; there is no replacement
arrangement, normalization or automatic start. The player title and duration
follow the actual audio context, including wraps and seasonal crossfades. The
original fade/tail is retained; endpoint silence is not proof of a seamless
musical repeat. A muted real-browser check verified genuine click-to-play,
seasonal switching and post-master gains of 0, 25, 50 and 100 percent for both
scores under the unchanged delivery CSP. This is not new listener/loop approval.

The private candidate build leaves the frozen bundle and live sender unchanged.
This browser integration is not integration into the mono native playlist,
actual AAC writer, constrained guest or YouTube soundtrack.

A current-source offline spherical reference now accepts a validated rendered
playback snapshot only when the soldering monitor's explicit preset is music.
It draws through the real room material, scene depth and panorama renderer;
this is not a flat image pasted over furniture. Omitting metadata resets the
monitor to unavailable rather than retaining the preceding title. The capture
adapter requires a separate explicit candidate and the existing room-message
size bound; there is no viewer-to-home route or new audio autoplay.

Three actual1920×1080 linear references passed: unavailable, accepted-three
Deck the Halls at its exact starting sample, then unavailable again. The two
unavailable frames were byte-identical;724 pixels changed within the visible
monitor region, alpha was unchanged, and the monitor placement was inspected.
A nonmusic preset rejects supplied playback artwork. This covers one room
pose/light context only. Native monitor compositing, changing lighting/occlusion,
motion-cycle coverage, paced encoding and audience playback remain unqualified.

A separate finite screen-response experiment now uses six fixed solid-colour
textures through the same screen material/panorama path, with ordinary lamps
all off and all on. The source hook is offline capture only, accepts no supplied
image/URL and restores original texture maps on success or failure. Twelve
actual references plus before/after reset captures completed on the existing
graphics backend;18 related capture/player/instrument tests passed.

Measured result: black plus the independent red/green/blue contributions
reconstructed held-out white exactly in both settings. A standard-sRGB grey
prediction differed from its held-out reference by at most one display-channel
level (maximum linear differences0.000790 and0.003356 respectively). No negative
predicted samples occurred. These are solid-colour response measurements, not
an arbitrary texture sampler, moving/occluded screen qualification or a native
streaming compositor. Texture filtering/projection remains the next open part.

Raw monitor texel sampling now has an isolated diagnostic path: bounded cube-face
readback plus high/low-packed UV and actual mip-level probes. Five real captures
completed; original materials were restored and an ordinary full-frame capture
before/after was identical. The player texture is the actual browser-generated
640×360 canvas, not an approximately redrawn native font. No live sender uses
these hooks or the comparison script.

For this one fixed view,8,928 affected cube texels used mip level2.3671875.
Native linear-light filtering with the correct vertical orientation produced
maximum display-channel error2 and mean error about0.16. Encoded-colour-space
averaging was substantially worse (maximum47), so it is not a suitable model.
These are measured residuals before spherical projection, not acceptance of
arbitrary textures, every view/lighting/occlusion context or native stream pacing.

An independent256-value browser-canvas/sRGB strip now measures the backend's
actual colour transfer, separately from any player image. The measured transfer
with linear-light mipmaps and byte-encoded mip levels reduced mean raw-texel
display error to about0.077 on both Deck the Halls and a held-out Silent Night
frame at0:10. Maximum error remains2; this is not an exact-match claim.

The next fixed-view experiment also measured cube-to-sphere weights using
independent one-hot texels. `MonitorProjector` keeps the exact source/backend
binding, immutable outputs and diagnostic-only admission; it does not change the
existing status projector or a live entrypoint. Actual cube pixels projected
through it differ from separate spherical references by at most1 display level.
Combining native texture reconstruction and projection gives maximum2 and mean
about0.075 over the74×48 region on both player frames. Captured texture, weights,
transfer and spherical reference bytes are digest-bound. These are one-pose,
one-light-context component checks, not whole-room, all-occlusion, writer,
container-resource, HA-to-viewer or live acceptance.

### Additional twenty: selections approved, arrangements not yet heard

1. The Holly and the Ivy
2. O Christmas Tree
3. The First Noel
4. God Rest Ye Merry, Gentlemen
5. O Come, All Ye Faithful
6. Coventry Carol
7. In the Bleak Midwinter — Holst melody
8. Carol of the Bells — instrumental, gently paced
9. Greensleeves
10. Scarborough Fair — traditional melody
11. Londonderry Air
12. Gymnopédie No. 1 — Satie
13. Gnossienne No. 1 — Satie
14. Clair de Lune — Debussy
15. Prelude in C Major — Bach
16. Original mellow organ groove — relaxed soul-jazz territory
17. Original floating winter theme — airy synths and spacious chords
18. Original reflective gospel-jazz tune — warm piano, slow soulful progression
19. Original winter shuffle — lightly upbeat, brushed rhythm and soft bells
20. Original late-night ambient tune — close to the initial room soundtrack

For 1–15, verify a historical public-domain melody/source edition before making
our own arrangement and recording. Do not copy a modern recording, score
arrangement or soundfont without its own suitable rights. Use the original
instrumental Shchedryk melody for 8, not protected translated lyrics. Numbers
16–20 are new-composition concepts, not existing recordings or covert copies.
Keep a per-track source/rights record and actual audio/timeline metadata.

Christmas mode should select the seasonal repertoire; retain nonseasonal
material for everyday playback. A specific rotation/order and finished audio
for the additional twenty are not yet approved. Keep pause, mute, volume,
truthful unknown-state handling and a gentle transition between selections.

## Requested songs not cleared for broadcast

- Sleigh Ride — Leroy Anderson, the tune Alex meant by “sleigh bells jingling”.
- Walking in the Air — Howard Blake, from The Snowman.
- Hallelujah — Leonard Cohen.
- Green Onions — Booker T. & the M.G.'s.

These remain requested references/potential licensed additions, not silently
discarded requests or cleared playlist assets. New compositions may share broad
qualities such as floating winter atmosphere, reflective gospel harmony or a
relaxed organ groove. They must be genuinely original, not protected melodies
modified and labelled “different enough”. Licensing for the actual songs is a
separate unresolved question.

## Non-Christmas direction

Alex also requested a separate everyday playlist: warm songwriting, reflective
folk/country-soul and mellow funk, with the same calm ambient/jazz treatment.
Named references are Paul Simon, Leonard Cohen, Joni Mitchell, Red Hot Chili
Peppers, The Highwaymen and Johnny Cash. A read-only review of his Spotify
Liked Songs supports personal recommendations; keep the private collection and
research details out of public source. No library or playback edits are part
of that research. Recommendations of protected songs are taste references,
not cleared recordings or permission to disguise their melodies as originals.
The everyday rotation and new finished performances remain to be selected and
reviewed separately from the adopted seasonal list.

## Delivery remains separate

The standalone original player artwork and timing model now exist in
`public/room-player-display.js`, with eight passing tests. They accept an actual
rendered playlist, its audio-clock position and optional measured audio levels.
Paused/ended/unknown states do not animate an invented EQ. Track selection wraps
at real duration boundaries; the display retains a visible Hans credit. A local
paused preview uses the accepted first three arrangements' actual durations.
After Alex found the initial flat list boring and approved the CheerLights-
inspired direction, the artwork was revised into original bevelled hi-fi panels,
a compact playlist, transport artwork, segmented measured EQ and a validated
optional CheerLights accent. No copied skin/assets or invented live colour.
The newer source now connects the soldering monitor's `music` preset to the
browser audio engine's actual source, Web Audio clock and post-volume analyser.
Only the existing original score actually selected is listed; this is not the
23-track rotation or the three accepted recordings. Before playback, failed
preparation and disposal show unavailable; pause freezes the measured position,
and muted/paused audio does not animate levels. Other monitor presets remain
replaceable. A private external-Brave fixture also passed muted real-Web-Audio
checks: advancing clock, measured signal, mute, frozen pause, seasonal selection,
stale fallback, disposal and zero policy violations under the unchanged site CSP.
That is isolated signal verification, not audible acceptance, full room UI,
deployed website or YouTube acceptance.
The newer full-room preview also passed its real Play/Pause, Christmas mode and
monitor-preset controls in external Brave at zero browser volume. The added
soldering-display selector is preview-only and disabled in the live observation
page. Switching away from and back to the player does not resume paused audio.
This verifies the local room controls, not audible output or deployed delivery.
Keep the saved capture candidate unchanged while its finite workload runs;
it does not cover this newer source or the newly requested room details.

Current acceptance covers the selected repertoire and the first three review
performances, not a deployed 23-track playlist, new monitor artwork or updated
YouTube audio. Prepare/review remaining arrangements, qualify actual playback,
track metadata, transitions, levels, resources and current-source renderer,
then follow the existing signed deployment and runtime gates. Do not replace
the healthy live soundtrack merely because this document is approved.
