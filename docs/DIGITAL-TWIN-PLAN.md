# Ambient Room: configurable digital twin

Status: agreed direction; implementation started locally. Not live HA integration.
SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by https://cheerlights.com/live/.

## Aim and boundaries

### Adopted design aim — 11 December 2026

Build a calm, understated digital twin that quietly connects interesting
real-world activity to details inside the room. People should only gradually
realise how much is happening. Keep additions within the scene: restrained
brightness, gentle motion and no attention-grabbing dashboard overlays.

Alex explicitly adopted this aim with “lock this in as the aim please” after
describing the room as “very calm and understated” and saying “people should
only slowly realise how interesting this is”. This is a design requirement,
not a reduction of the existing full-room integration scope.

One monitor should offer an original old-school music-player preset as an
homage to CheerLights. Show the real playlist, highlight the tune actually
playing and include a restrained graphic EQ. Derive playback indication from
the audio clock, not the room animation clock; any moving level meter must
follow actual audio, not pretend that random animation is measured sound.
Paused, muted and unavailable playback should be shown honestly. Keep the
monitor surface replaceable with other finite, validated presets in future;
do not turn the homage into copied artwork, an arbitrary URL or a live desktop.
Preserve the visible h/t to Hans Scharler.

### Approved small discoveries — 11 December 2026

Alex approved these ideas with “Love these ideas - add them in please”:

1. Rain across the bay-window glass, plus occasional decorative passing
   headlights after dark. Rain follows reported weather; headlights are an
   artistic effect, not claimed detection of traffic or visitors. Hide the
   night effect when daylight state is unknown/unavailable.
2. Tiny movements while each printer is printing and a restrained warm glow
   when it reports completion. Never infer completion from elapsed time or
   invent a working printer feed; stale state removes the effect.
3. Panda settling down and Riley occasionally stretching or changing resting
   position. These are character animations while their manual presence helper
   is enabled, not observations of the real animals' activity.
4. Soft CheerLights colour spill on nearby surfaces, shared with the actual
   shelf/tree/collar colour and extinguished when that colour is unknown.
5. An optional late-night workshop scene with desk lamps visually prominent,
   dim windows and quieter music. Keep it a rendering/audio preset, not a
   physical lights command, automatic routine or fabricated daylight reading.

All five are implementation work, not claimed live features. Preserve calm
motion, manual/physical separation, privacy and the existing qualification and
deployment gates. Do not overwrite an active saved capture with changed source.

Local source now includes softened rain/night-only decorative headlights,
confirmed printer completion glow, Panda's small settling weight shift/head nod
and Riley's restrained stretch. The pet gestures share the16s seamless period,
leave rug anchors unchanged and reset when presence is absent/unknown. Twelve
pet/layout/animation tests pass. Nearby shelf wood and printer finishes are now
tuned to receive the existing CheerLights source softly, without extra lights
or baked-in coloured emission. Eight focused light/source/pet tests pass, but
actual reflection appearance is not yet qualified. A local “Viewing mood” selector
now offers Normal and Late-night workshop. Late-night uses 73% of the normal
exposure and 65% of the user's browser volume setting; returning to Normal
restores the original exposure without cumulative dimming. It preserves mute,
does not start music, and is disabled for offline capture. The binding receives
only renderer/audio controls, not observed room state or a home-command client.
This is a viewing preference, not fabricated nighttime or changed lamp states.
All newer visuals still need actual delivery checks; this preset is not yet
part of the website deployment or the shared YouTube broadcast.

Late-night local qualification: 23 focused viewing/music/audio tests passed.
The actual room page was built in memory and checked in external Brave with
the existing Worker CSP. Selecting Late-night and restoring Normal left the
visible tall-lamp, outside and Christmas controls unchanged, kept volume at
zero and playback paused, and visibly dimmed the rendered view. This is local
preview evidence, not proof of HA delivery, live audio or target-guest pacing.
The temporary preview was closed; the frozen capture bundle was not changed.

Christmas mode should select a playlist of recognisable Christmas melodies in
soft old-school synth sounds, not merely a generic winter score. Alex clarified
that “sleigh bells jingling” meant the tune **Sleigh Ride**, not percussion alone.
That requested tune remains pending rights confirmation; do not assume age or
a new synth performance clears composition rights. Use verified public-domain
melodies with new original arrangements/recordings for the initial playlist,
such as Jingle Bells, Deck the Halls and Silent Night. Keep existing rights,
listener-preview, opt-in and live-delivery gates. No new live selection is
approved by this design note.

Alex subsequently requested separate tune previews **before** building them
into the playlist, ambient room or CheerLights Live homage, and specified a
MIDI theme. The review direction is soft General-MIDI-style electric piano,
music box/celesta, synth strings and bass. `scripts/preview-christmas-midi.mjs`
creates private standalone WAV and standard MIDI previews; it is not imported
by the room or sender. Wait for Alex's choices before integrating these tunes
or building the player against them. Do not treat generated audio, a decoded
file or appreciation of earlier work as acceptance of these new performances.

Latest listening feedback supersedes the bright MIDI sketches: Jingle Bells
was too pointed, and Silent Night also needed a mellower treatment. MIDI should
be a subtle texture, not the defining sound. Alex returned to the original
ambient direction: **chill, ambient, cool**, laid-back with jazz thinking and
only an occasional upbeat tune. Rework the first three with rounded electric
piano, softer attacks, warmer extended chords and light swing, and wait for
his review before creating the rest or integrating them. The generator's
`--laid-back` option produces this separate revised set without replacing the
first previews. These are review candidates, not an accepted playlist.

Future target: 10–20 ambient playlist tunes, including some Christmas tunes.
Green Onions and similar relaxed grooves are requested references/potential
additions; keep the actual protected composition pending rights confirmation.
Do not silently substitute a sound-alike or treat synthesising it ourselves as
composition clearance. No additional tunes are to be made before Alex reviews
the reworked first three.

Update: Alex subsequently accepted the laid-back first three (requesting cleaner
polish), selected the soldering-desk monitor, and approved all twenty additional
choices with “Great - I love all of those - lock these in”. The adopted list,
stable selection numbers and remaining listening/rights/delivery boundaries now
live in [PLAYLIST.md](PLAYLIST.md). It contains 23 selections/concepts total;
this supersedes the earlier numerical target and first-three-review wait.

Alex requested a more accurate, extensively changeable room using the privately
supplied December 2026 photos and explanations. The digital room will follow
Home Assistant through MQTT. Start read-only: no viewer-to-home control and no
automatic physical actuation. Keep the current gentle soundtrack and known-good
YouTube loop until a replacement has passed local and live acceptance.

Alex added on10December2026: Christmas mode should play Christmassy ambient
tunes. Use a gentle original seasonal score while `christmas.mode` is on and
return to the accepted everyday music when off. Keep browser playback opt-in
and retain user volume/mute settings across mode changes. Do not copy commercial
recordings or assume that a familiar carol arrangement has broadcast rights.
Preview and obtain listener acceptance before changing active audio. Automatic
mode switching, transition/loop qualification and actual guest/YouTube listening
remain required; an offline music preview does not complete this integration.

Local candidate: the async `prepareSeasonalSoundtrack` entry point prepares the
same original seasonal PCM in a dedicated worker, then exposes opt-in playback
and explicit fresh/unknown Christmas-state selection. Twelve focused tests cover
PCM identity, bounded track transitions, mute/pause, stale fallback and worker
cleanup. The room page and sender do not select it yet. Obtain listener
acceptance and qualify actual browser transitions before wiring it into the
existing scene and the separately constrained broadcast audio path. Do not
rebuild a frozen scene bundle while its capture workload still uses it.

Photos, annotations identifying people/vehicles, EXIF, readable screens, household
entity IDs, addresses and credentials stay outside this public repository.
Screens use invented or explicitly approved content, not desktop mirroring.
Do not reproduce precise exterior identifying details. No uploads of reference
photos to external services. Preserve Hans credit in source and the audience
experience, and GPL-3.0-or-later notices.

## Room layout to reconstruct

- Working couch along the wall, wooden working desk in front, laptop and monitor
  on an articulated arm. Curved tall lamp at the bay end, small table lamp at the
  door end. Keep these separate from the visitor seating and electronics bench.
- Guest couch with a white work desk in front; radiator behind the couch.
- Three-sided bay: narrow left/right windows and larger centre window, vertical
  blinds, rounded ornament on centre sill and radiator beneath it. Exterior is a
  stylised front area, not a reconstruction of identifiable neighbouring houses.
- L-shaped dark-wood/black-frame printing and soldering desk: monitor, raised
  monitor shelf, blue soldering mat, tools and cable detail. Gaming chair faces
  the desk. Alternating white/black SKADIS tool boards on its left.
- Right-hand shelving: individually visible LEDs sharing one power source,
  A1 mini, four-filament AMS Lite, Remote Lab display and Raspberry Pi.
- Tall white wardrobe beside the bench: H2C on the main shelf, two AMS units
  above, TPU feeder on the printer's left, accessories/storage below.
- Main ceiling pendant with dark drum shade and decorative ceiling rose; rug,
  carpet, trim, doorways and side tables give the room its character.

Dimensions, obscured surfaces and exact coordinates remain approximate. Keep
object placement configurable rather than baking it into the state transport.

## Independently controllable objects

| Object | Inputs | Visible result |
| --- | --- | --- |
| Tall lamp | on/off; later supported brightness/colour | Bulb, shade and warm light spill |
| Small lamp | on/off; later supported brightness | Shade glow and light around its table/couch |
| Bench LEDs | One group on/off; later brightness | Individual warm points and bench illumination |
| CheerLights Easter egg | Public CheerLights colour, separate from HA lamp/bench circuits | Exposed RGB LED points under the front edge of the shelf above the A1 Mini, with gentle coloured spill onto the printer and wall |
| Ceiling light | on/off; later supported brightness/colour | Pendant glow and general room lighting |
| Working monitor | Independent enabled/content selection | Safe procedural project/code/music/status graphics |
| Bench monitor | Independent enabled/content selection | Safe project/printing/Remote Lab graphics |
| Bay environment | Day/dusk/night; clear/cloud/rain/storm | Exterior colour, window light, rain and restrained lightning |
| A1 mini / H2C | Independently idle/printing/paused/complete/fault/unknown; progress | Head motion, stylised growing print, local progress indication |
| Panda | Present/absent/unknown | Dog resting on rug; restrained breathing/stretching |
| Heating | Demand on/off/unknown; measured temperature if available | Subtle radiator warmth indicator; temperature on an agreed display |

Realistic dog appearance needs a supplied reference; do not invent identifying
markings and claim them accurate. A manual HA presence helper is the initial
proposal, not inferred occupancy. Printer status/progress does not reveal the
actual printed model unless separately agreed. Heating demand is not measured
radiator temperature. Real weather and creative weather must be visibly distinct.

### CheerLights shelf strip

Alex requested this additional feature on 9 December and supplied another private
photo to confirm the placement. Keep the warm spotlights separate. Use the public
CheerLights channel's validated hex colour, not executable scene commands. The
local server fetches a fixed HTTPS endpoint on demand with a shared 20-second
cache, timeout, response-size limit and no credentials. A failed or stale feed
goes dark rather than inventing a fresh colour. A colour unchanged for hours is
still current when the public endpoint has been successfully checked recently.

The interactive scene now has the separate strip and feed client in local source;
this is not yet a deployed YouTube feature. Offline panorama capture deliberately
does not fetch changing public data. A streaming implementation must composite
the strip's colour dynamically and needs separately covered public-feed egress
or an approved local relay. The existing one-lamp live-change approval does not
silently authorise this new network path. Retain the audience-facing h/t to Hans.

## State and delivery design

`devices → HA → retained MQTT state → restricted subscriber → scene → encoder → YouTube`

- Use one allowlisted state channel per object/property and a versioned bounded
  payload. Keep credentials, broker addresses and entity bindings private.
- Separate geometry/materials, object state, safe display content and delivery.
  Local preview uses the same validated value vocabulary but never pretends to
  be connected to HA. No arbitrary URLs, HTML, scripts or shell commands in MQTT.
- State messages include observation time and distinguish on/off/unknown/
  unavailable. Retained last state alone does not establish freshness. Subscribe,
  reconcile initial state, and resynchronise after reconnect. Fail visibly stale.
- Proposed initial liveness: native HA publication on change/startup plus a
  30-second state refresh, with a 90-second age limit. These are engineering
  proposals to validate, not installed automation or agent polling.
- Subscriber credentials must permit only the agreed topic reads. Prove allowed
  reads AND denied publication/unrelated subscriptions at the actual broker.
  Grant no broad HA token to the rendering guest. Validate normal TLS trust/name.
- New broker ACL/configuration, HA automation and guest egress changes need
  explicit scoped approval and preservation of existing household clients.
- MQTT transport is not internet viewer interaction. YouTube viewers share the
  same room state and can rotate the spherical view, not walk independently.
- The existing packet-copy loop has baked pixels. Dynamic output requires
  continuous compositing/encoding. Matching on/off panoramas can reduce render
  work; overlapping light spill means several lights cannot always be added as
  independent flat masks. Compare that approach against full scene rendering.

### Adopted native renderer direction — 11 December 2026

Alex accepted and asked to lock in the recommendation for a small Rust compositor
prototype, compared with the Python implementation before any wholesale rewrite.
This supersedes pursuing a browser inside the streaming container.

1. Prepare source-bound room geometry, lighting responses and animation assets
   offline. Keep the accepted corrected doorway, spherical camera, privacy,
   GPL-3.0-or-later and visible h/t Hans Scharler. Offline asset preparation and
   the existing browser preview are distinct from the live container workload.
2. Keep the actual live state, compositing and encoding pipeline inside
   `ambient-room`. MQTT supplies validated observations; Rust is the candidate
   compositor; FFmpeg/libav remains responsible for H.264/AAC encoding and
   delivery. Reuse the read-only subscriber and accepted audio path where useful;
   replacing the MQTT stack or writing a codec is not part of this decision.
3. Implement parameterised visual components, not a whole-room capture for every
   possible state combination. Preserve light spill, depth/occlusion, animation,
   safe monitor content and original audio-clock synchronisation. A Rust port
   of the existing fixed-context restriction would not finish this work.
4. Compare a bounded Rust prototype with Python using identical admitted assets,
   state transitions, audio and output settings. Both must exercise real frame
   production and encoding inside the existing container limits: one CPU,
   512 MiB sender memory,32 tasks,1080p20 and the unchanged lag guard. Count all
   children, startup/assets, allocations, CPU, peak cgroup memory, frame-time
   spikes, dropped/late frames and real decode results. Use offline targets, not
   competing senders. Existing NumPy/FFmpeg code is already native; Rust is not
   presumed faster and fewer allocations alone are not delivery acceptance.
5. Adopt Rust only on measured benefit with visual/state correctness retained.
   Keep the Python baseline and qualified assets intact. Verify coupled lighting,
   overlapping objects, all requested component types, unknown/stale recovery,
   audio and actual YouTube360 playback before claiming full-room delivery.

No browser sandbox relaxation, extra resource/host, toolchain installation,
new dependency, publication, deadline extension or broadcast authority follows
from this design decision. Check applicable signed coverage before those actions.
Do not continue the browser-policy trial under its unused approval. The bounded
Rust/Python comparison has now passed; Alex selected Rust. Follow the adopted
completion plan below rather than another fixed-context atlas or an unmeasured
wholesale rewrite.

## Shared renderer direction — 11 December 2026

Alex explicitly prioritised the continuous live stream over the synthetic test
page and requested merging them. Use one room model and shared typed state,
with the stream as the primary output and the test page as viewer/controller.
Keep output pacing separate from CPU quotas: removing an artificial renderer
CPU cap must not remove frame pacing, memory/task limits or the lag guard.
Context preparation must not block frame delivery; unsupported or preparing
contexts select holding rather than stale room pixels. Interactive browser
exploration may remain a separate view of the same model/state, not a second
independent room implementation. Container consolidation remains proposed until
the combined workload and any required resource/deployment approvals are proved.
This direction does not itself authorise changes to signed resource controls.

## Adopted completion plan — 11 December 2026

Provenance: Alex requested a numbered list of remaining work, then explicitly
said "set this as the plan and goal" for the twelve items below. This is the
current execution plan, superseding the older eleven-item progress count.
The Rust prototype comparison is complete; it does not close these integration
items. Report each closure with evidence and keep incomplete items open.

12 December: Alex asked about Godot rendering, collisions and physics, then
selected a small Godot comparison before further Rust asset rebuilding. This is
an authorised experiment, not adoption of a whole-room migration or closure of
the Rust integration requirements below. Existing stream and publication gates
remain unchanged. See `experiments/godot-room/` and the current status for results.

Goal: complete the full Rust-backed Ambient Room digital twin, qualify it inside
the existing container limits, and deliver the approved YouTube live stream and
repository updates. Plan adoption does not grant new execution rights: obtain
any missing deployment, replacement-event or publication approval before acting.

1. **Finish Rust integration.** Move remaining motion, lighting and display
   composition into Rust; retain Python as an explicit comparison reference.
2. **Support changing room combinations.** Prepare source-bound parameterised
   assets rather than relying on one fixed lights/pets/modes configuration.
3. **Complete HA bindings.** Resolve unconfirmed lights and unavailable printer
   feeds; preserve explicit unknown/unavailable information where unresolved.
4. **Connect all MQTT inputs.** Verify all18 topics, independent updates, expiry,
   disconnect and recovery through the actual container pipeline.
5. **Qualify every light.** Tall, small, bench and ceiling, including combined
   lighting, cast shadows and light spill.
6. **Carry animations into Rust.** Panda, Riley, printers, wardrobe, Scalextric,
   weather and heating, retaining the agreed understated appearance.
7. **Finish CheerLights and Christmas.** Shelf strip, tree and Panda collar;
   tree twinkling and angel, with shared colour and stale-state behaviour.
8. **Finish monitors and music.** Understated retro player, actual now-playing
   display, seasonal playlists and confirmed composition/recording rights.
9. **Test the complete workload.** Sustained1080p20 with audio under existing
   CPU/memory/task limits and lag guard, not merely the short lamp fixture.
10. **Package reliable operation.** Complete dependencies, startup checks,
    holding frames and guarded recovery, with no runtime browser.
11. **Go live on YouTube.** Obtain replacement-event approval, deploy the
    qualified renderer and check sound, latency and360 viewing.
12. **Commit and push.** Publish completed work and updated guidance only with
    required approval, preserving privacy, GPL-3.0-or-later and Hans's h/t.

Start with items1–2. Existing signed scopes, expiries, resource limits, review
requirements and separate backend/website/sender lifecycles remain unchanged.
This plan does not authorise physical device commands or copyrighted music.

## Delivery order and acceptance

### Restricted receiving broker design (not deployed)

The existing Home Assistant addon authentication plugin did not enforce the
attempted per-user native ACL as expected. Keep its original household setup;
do not weaken or repeatedly patch that authentication path. The current design
is a one-way exact-topic native bridge into a separate TLS-only Mosquitto broker
in the ambient container. Enforce separate write-only bridge and read-only
renderer credentials there. This adds an inbound service/firewall exception and
needs its own exact security review and signed approval before deployment.

The subscriber supports an optional absolute `ca_file`, scoped to its SSL
context, with certificate-chain and DNS-name verification unchanged. It does
not install global roots or turn on an actual connection by itself. Package
security, bridge identity, real ACL denials, freshness/reconnect, guest isolation
and actual YouTube lamp playback are still delivery gates. Local fixture
AppArmor denials must be resolved through permitted configuration paths, never
by bypassing or disabling the profile.

1. **Local foundation (started):** save this plan, introduce independently tested
   scene-state values, add four independent light controls to the existing model.
   Keep every control labelled simulated. Geometry revision remains incremental.
2. **Accurate layout:** configurable object placement; both couches/desks, printer
   wardrobe, shelving, tools and gaming chair. Inspect against private references
   with Alex; no false claims of measured dimensions or photogrammetry.
3. **One real lamp:** least-privilege MQTT subscriber and HA publisher, reconnect/
   stale tests, matching visual state. Alex changes the physical lamp for final
   validation; never actuate it automatically as a test.
4. **Dynamic stream:** measure finite CPU/RAM/frame timing and encoded quality on
   the actual guest; preserve gentle audio, 360 metadata, Hans credit and existing
   stop deadlines. Keep a working fallback before switching the approved stream.
5. **Expand:** remaining lights, separate monitor content, weather/daylight,
   heating, both printers and Panda. Validate each source before claiming live.

At each stage: deterministic tests, actual visual checks, failure/reconnect tests
where relevant, applicable review/security gates, and explicit local-versus-live
status. Verify encoded output and actual YouTube playback after deployment; a
running service is not audience acceptance. Do not silently change bitrate.

## Future addition — mobile-friendly stream invitation (requested by Alex)

Requested by Alex on 10 December 2026 after a phone browser displayed the raw
360° panorama and YouTube's unsupported-browser warning. Deferred work only;
no page, thumbnail or live-stream setting has been changed for this item.

Add a shareable, mobile-friendly landing page with a sensible static room
preview and a prominent “Watch in the YouTube app · explore in 360°” link to
the current stream. Explain that some mobile browsers cannot display YouTube
360° video correctly. Keep the Hans Scharler h/t visible and use rendered
artwork, not private reference photographs.

Acceptance: readable on a narrow phone screen; invitation shown without
autoplaying a distorted panorama; working current-stream link; clear app/browser
guidance. Test actual iOS and Android link behaviour, including when the app is
not installed. Do not promise that a web link can force the app to open or that
our page can replace YouTube's own unsupported-browser playback view.

## Future addition — Briar presence (requested by Alex)

Add an optional visualisation of Briar in the room, connected to the Briar API
and showing what they are up to. This is a future item, not an implemented API
integration or an addition to the current eleven-item completion checklist.

Future design direction agreed by Alex on 10 December 2026: a small,
recognisable personification of Briar, with a nearby display showing approved
API activity, not a science-fiction robot. The agreed visual direction is
approachable, grounded, warm and quietly confident: short hair, natural
features, a slight smile and dark knit, soft daylight, warm materials and subtle
botanical briar details. No default glowing circuitry, holograms or futuristic
laboratory. This replaces the earlier "Lost in Space" direction for this future
room addition; it does not replace existing avatars or publish private assets.

Seasonal detail agreed by Alex: when Christmas mode is enabled, Briar wears a
Christmas hat. Remove it when the mode is off; treat it as decoration, not an
emotion or activity signal. This remains part of the deferred Briar addition.

Stillness is the default. Animate only from genuine task, playback, approval or
connection events, not invented emotions or simulated thinking. Broad activity
states are proposals pending the actual API contract, not implemented mappings.
The representation is a fictional personification, not a claim of a physical
body or human biography. Use Briar and they/them.

Any activity caption must be an explicitly approved, public-safe summary; never
relay raw prompts, messages, tools, customer/project names, files, credentials
or inferred private activity. Underlying identity records, source portraits and
workspace assets remain private; this plan records only the outward design
direction Alex explicitly approved here. Select and approve the actual artwork
before audience-facing publication.

Before implementation, establish the actual API contract, authentication and
permitted public fields. Prefer a least-privilege read-only adapter publishing a
small typed MQTT record with observation time and expiry. Keep credentials on
the trusted adapter, not in the browser or video. Lost/expired status must show
unavailable, not leave Briar apparently working forever. Offer a private/off
mode and test disconnect/recovery and the actual audience-visible result.
Alex explicitly deferred this addition: no modelling, API connection, credential
creation or live publication starts from this backlog entry. It does not expand
the current eleven-item goal. Preserve GPL-3.0-or-later and the visible Hans h/t.

## Local implementation checkpoint

- Named placement anchors now separate the working/guest couches and desks,
  L-shaped bench, gaming chair, tool racks and printer wardrobe. Coordinates
  remain approximate and editable in `public/room-layout.js`.
- Original procedural workshop geometry includes the blue mat, raised monitor
  shelf, A1 mini/four-reel feeder, shelf LEDs, small lab display and open H2C
  wardrobe with two AMS units and left-mounted TPU feeder.
- Four light groups and two monitor controls operate independently in preview.
  Display content selection, printer animation and real state remain later work.
- Automated state/layout/geometry tests and the existing video integration test
  pass. These do not replace visual acceptance against the private references.
- Full and reduced-quality isolated Brave captures timed out; no unsafe WebGL
  flag or browser security relaxation was added. Alex accepted the local preview
  after screenshot-driven corrections. Reduced capture mode is a development
  aid, not validation of a newly encoded 360-degree video or stream quality.
- The active container, MQTT configuration and YouTube feed are unchanged.

## Optional ideas, not extra committed requirements

- Soldering scene: brighter bench and a small fictional project animation.
- Quiet printer completion message on its own monitor.
- Settling-down scene coordinating visual lights and display content.
- Safe Remote Lab availability display; no private logs or control information.

Agree which real signals reach YouTube: light, heating, printer and dog presence
can reveal household activity. Local integration does not itself authorise
broadcasting every signal. No automatic renewal, schedule, purchase or wider
home automation is introduced by this plan.
