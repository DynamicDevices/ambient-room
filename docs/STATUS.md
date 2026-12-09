# Ambient Room — project status, 9 December 2026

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

## Not yet implemented or resolved
- Home Assistant API discovery worked read-only; there is no state subscription,
  live lamp rendering, viewer-to-home control or digital-twin runtime yet.
- Geometry is approximate, not photogrammetry. The streamed picture is a static
  loop, not live scene-state animation.
- YouTube's low-bitrate warning remains unresolved. More bitrate alone cannot
  recover source detail or establish a faster/slower uplink diagnosis.
- This is a finite prototype, not an unattended production service. Review its
  existing shutdown deadlines and privacy/security requirements before reuse.

## Validation and privacy
Six automated Node tests pass, including deterministic rendering, attribution,
real H.264/AAC decode, loopback request boundaries and both soundtrack generators.
Sender tests exercised packet timestamps, real-time pacing, deadline handling and
untrusted-certificate/wrong-hostname TLS rejection. Source changes are locally
self-reviewed, not independently reviewed or approved by Preloop.
Reference photos, readable household screens, credentials, personal entity IDs,
guest addresses and private deployment receipts are outside public source.
Detailed validation: OFFLINE-DEPENDENCY-REVIEW.md and SOURCE-REVIEW.md.

GPL-3.0-or-later. h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk.
No Hans code, artwork or recordings were copied. Assisted-by: Briar.
