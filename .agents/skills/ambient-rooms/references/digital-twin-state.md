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

## Acceptance before expanding

Use controlled synthetic on/off/unavailable inputs first; test the masks and
state transitions without household credentials. Then validate an authorised
real device transition with the user: HA state, rendered change, encoded output
and actual viewer playback. Do not automatically switch a physical light as a
test. Measure renderer/encoder resource use and end-to-end delay; local response
and YouTube audience latency differ. Preserve visible Hans credit and GPLv3+.
Do not call a static loop a live-state digital twin before this path works.
