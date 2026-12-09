# Initial source publication review — 9 December 2026

Reviewer: Briar, local self-review at Alex's explicit project-local selection.
Not independent approval or a Preloop review. No fabricated review status.

## Candidate and scope
Repository: DynamicDevices/ambient-room. Signed local baseline:
b8e5a69fce4d84411bec05127c0b3a850a1faa96, tree
59f61333c18191b74ff2f8f04e1e839c0c358edf.
Review covers the complete initial source candidate: baseline scene/server/UI,
audio-enabled service changes, panorama capture/local player, original scores,
guest sender/tests/templates, dependency builder, documentation and skill refs.
Exact final tree and secret-scan receipts are retained privately before push.
No generated media, dependencies, photos, credentials or private deployment
records are published. Original signed history is preserved, not rewritten.

## Findings and disposition
- Updated stale README/status claims: the separate sender has actually been
  used for an unlisted YouTube trial; HA discovery is not a working digital twin.
- Removed private deployment/credential identifiers and unlisted event links
  from the release documents; originals retained outside public source.
- Excluded the host-specific golden-template attestation helper from publication;
  kept the local file. Guest firewall uses documentation-only DNS placeholders,
  retains default-deny policies and must be configured before real deployment.
- Sender keeps secrets out of argv and diagnostics, verifies certificate and
  hostname, reads a systemd runtime credential and has no automatic renewal.
  Host-key encryption on unencrypted storage does not defeat guest root.
- Local web services remain loopback-only, reject cross-origin/cross-site
  requests and serve explicit assets rather than arbitrary filesystem paths.
- Rendering uses a new credential-free headless profile, not a user's session;
  default browser sandbox retained. Generated outputs stay in ignored artifacts.
- Music is procedural/original. Tests cover deterministic output, clipping and
  the seam, not whether a listener likes the genre or hears the live player.
- The 12-second gentle trial can cut a longer musical progression. It is an
  early prototype, not a claim of a seamless full-length musical arrangement.
- Hans attribution and GPLv3-or-later remain in source, skills and delivered
  experience. No claim of Hans's endorsement or rights to third-party music.
- Skill scanner's two LOW GPL-boilerplate flags are recorded and triaged in the
  dependency review; no suppressions or licence edits used to obtain acceptance.

## Validation and residual limitations
Integrated npm tests: six pass. Real H.264/AAC service encode/decode and request
boundaries, deterministic visual changes, attribution and original scores tested.
Finite sender timeline/pacing/deadline and real-mux TLS-rejection tests passed on
the deployed source candidate. Real YouTube picture, look-around, listener-
confirmed audio and sender restart/reconnection exercised; gentle media restored.
Candidate and existing signed history are secret-scanned before publication.
There is no configured GitHub Actions workflow for this initial source release;
local checks are not represented as a remote CI run. Existing gates are not
disabled or bypassed. No source-publication approval is inferred from this file.

Remaining: YouTube low-bitrate warning; approximate room accuracy; live HA
subscription/render layers; broader compatibility, adversarial and production
qualification. No new cloud service, household actuation or runtime policy change.

Assisted-by: Briar
