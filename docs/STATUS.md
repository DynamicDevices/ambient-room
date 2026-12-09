# Current prototype checkpoint — 9 December 2026

## Working locally

- 2D server-rendered H.264/HLS prototype: `http://127.0.0.1:8787/`.
- Photo-referenced interactive 3D room: `http://127.0.0.1:8787/explore/`.
- Original approximate model: bay window/blinds, radiator, sofa, curved lamp, work desk/chair, equipment shelving, white table and generic screens.
- Alex's corrections: sofa faces into the room; white table is against the wall opposite the bay window, leaving the centre clear. More photos can refine placement and dimensions later.
- Dollhouse orbit/zoom and fixed-position look-around modes; simulated lighting/monitor/daylight controls; optional original browser-synthesised tune.
- P0 h/t to Hans preserved in project guidance, the reusable project-local skill and audience-facing credits; original material remains GPL-3.0-or-later.

## Evidence and limits

- Four automated tests passed: rendering/commands, attribution propagation and actual H.264 decoding/service boundaries, including the 3D routes.
- Browser checks demonstrated orbit changes, both camera views, lighting controls, working audio samples and pause, and a 390px mobile layout with no horizontal overflow. No external requests were made by the 3D page.
- The earlier browser console's 404 errors were requests for a missing favicon, not failed scene assets. This cosmetic issue remains; do not describe the console as completely clean.
- Reference photos remain outside the repository and web routes. Model geometry is approximate; photographed screen contents are not reproduced.
- This is browser-rendered 3D, not a 360-degree video encoder or YouTube feed. Audio is local Web Audio, not muxed into a broadcast. Home Assistant is not connected.
- Public DD repository was created, but implementation remains local pending required publication review/admission and CI. A signed local checkpoint is not a reviewed release or public-source publication.

## Next action

Alex checks the corrected layout first. Then prepare the requested local-Proxmox container and DD YouTube feed: verify actual host/guest identity, intended channel and visibility, credentials and scoped deployment/publication authority. Keep HA integration read-only and entity-allowlisted when selected. The current development approval excludes cloud spending, public broadcasting, unrelated resources and security-rule changes. Do not start a broadcast under that approval.

Alex praised the prototype and gave “K+++ for great work” in this chat; this records project feedback only, not a change to any global feedback ledger or authority.

Assisted-by: Briar
