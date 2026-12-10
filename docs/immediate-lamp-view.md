# Immediate tall-lamp view

GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — CheerLights Live / Dial-Up Dusk: https://cheerlights.com/live/

The protected website can now follow the real tall lamp without waiting for a
YouTube video buffer. YouTube remains a separate, delayed broadcast.

`Home Assistant → exact-topic TLS MQTT → container relay → signed HTTPS → fixed Durable Object → authenticated WebSocket → WebGL frame`

Only the tall lamp is live. Its local toggle is disabled; the other controls are
explicitly local previews. No visitor can send commands to the home. Unknown,
unavailable and stale states are not presented as off. Source observations expire
after90seconds; a disconnected browser immediately returns to unknown.

## Components and boundaries

- `scripts/guest/lamp_feed.py` reuses Python/Paho, a latest-only queue, fixed
  publisher hostname, certificate verification and a reusable HTTPS connection.
  IPv4 resolution happens at startup; the dedicated UID's default-deny firewall
  permits only the explicitly qualified destination addresses. New addresses
  require a separately checked scoped rule update, never broader egress.
- `cloudflare/lamp-live.mjs` accepts bounded, fresh HMAC-authenticated writes
  only. It rejects conflicting/reordered observations, retains only latest state
  and freshness, and serves one fixed object. Ordinary accepted sockets enforce
  session-expiry timers and reject incoming control messages.
- `cloudflare/worker.mjs` preserves Access OTP plus independent RS256/JWT and
  exact-email checks. The machine-write hostname provides no state-reading route.
  Browser sockets require the same-origin viewer and an unexpired login.
- `public/room-live.js` handles validated messages, freshness and reconnection
  without household credentials. Deterministic capture never starts this feed.
- The hosted build opts into live state. Local previews stay local. Model geometry
  is unchanged; native-resolution rendering and cached static shadows reduce work.

Deployments require the applicable signed scope and private configuration. The
publisher key belongs in the vault, Worker secret and encrypted systemd credential,
never assets, source, argv or logs. The corresponding-source download excludes
private configuration and photographs. Access must not be relaxed to debug it.

## Trial result and limitations

Two real transitions measured approximately0.45seconds for off and0.24seconds
for on, from HA's observation timestamp to completed WebGL GPU work. Conservative
interhost clock bounds from the measured API round trips remained below1second.
The full local SSH-request-to-render times were1.06seconds and1.01seconds;
command transport, HA observation and browser rendering are different stages.
This is not independent physical bulb sensing or display-scanout measurement,
nor a percentile/long-run guarantee. Alex accepted this result on9December2026.

The known initial on state was restored and verified. Existing YouTube settings,
original music, spherical capture, access allowlist and shutdowns were preserved.
The new relay is a finite trial, not an always-on deployment. Current runtime
limits and private receipts are deliberately not published here.

44 Node tests and2 Python relay tests passed. The real Worker-runtime test covers
WebSocket fanout, expiry closure and command rejection. Review for this trial was
explicitly local self-review, not independent/Preloop review. No source push was
part of this deployment.
