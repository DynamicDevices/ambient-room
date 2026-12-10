# Ambient Room: configurable digital twin

Status: agreed direction; implementation started locally. Not live HA integration.
SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by https://cheerlights.com/live/.

## Aim and boundaries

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
