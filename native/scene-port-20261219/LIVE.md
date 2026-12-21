# Native live sender

GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by [CheerLights Live / Dial-Up Dusk](https://cheerlights.com/live/).

The accepted scene is constructed offline from Three.js and rendered by native
EGL/OpenGL, then encoded with native VAAPI H.264. No browser or CDP runs in the
live path. The original source observer stays in CT105; local admission and
stereo AAC packet-copy muxing run beside the renderer on the admitted workstation.

Private authority selection lives outside this repository in the admitted
account's `.config/ambient-room/runtime.json`. It selects the development
proposal, its digest and the execution subject; it does not grant authority.
Every consequential operation still verifies the original signature, current
actor, expiry, revocation and bound files. Host routes, key fingerprints and
accepted-scene locations come from that signed grant. Preparation freezes the
private selection and all compiler, scene and font inputs in the final source
closure. Production also requires its separate signed configuration and actor.

`prepare-native-live-trial.mjs` freezes existing inputs without broadcasting.
`run-native-live-trial.mjs` is the separate, finite production entrypoint.
`native-live-sender.py` copies admitted H.264 and accepted 48 kHz stereo AAC to
YouTube over certificate-verified RTMPS. A synchronous mux acknowledgement does
not prove YouTube playback or audience acceptance.

The development workflow grant cannot launch a broadcaster. Production requires
a separate exact signature binding integrated source/build/configuration,
channel/event, protected credential delivery, reviewed network/credential
containment and the finite cutoff including shutdown. No key belongs in argv,
logs, source, receipts or a checked-in configuration. The production selector
does not create an event, obtain a credential, or grant itself permission.

Preparation freezes inputs, not a launch-relative deadline. Live consumers use
the verified production cutoff/expiry and the actual owning unit's monotonic
entry time; startup remains 150 s from that entry, never from a later consumer.
Changed native C++/headers are rebuilt offline in the existing bounded build
unit; old runtime evidence does not qualify the rebuilt executable. The shared
framebuffer restores colour draw/read buffers after shadows and checks colour
state before drawing. Diagnostic readback rejects an all-black RGB result.

Source stage/unit identity is frozen before launch so even a malformed startup
reply can be reconciled. A failed remote startup independently attempts owned
cleanup; a missing invocation receipt does not veto an exact stage-owned stop.
Finalisation errors still run close, with finalisation and cleanup recorded
separately. No unrelated unit or changed known invocation is stopped.

The original source freshness/replay, clock uncertainty, cumulative 1 ms clock
slew, 2 s source-control lease, 2 s video-lag and bounded queue guards remain.
Known source-route stalls may stop a live trial. There is no stale fallback,
automatic restart, frame dropping or silent guard relaxation.

A trial lasting at most 600 s **including setup and shutdown** can intentionally
stop before the configured 600 s media timeline completes (12000 frames at
20 fps, or 6000 frames in the explicit native10 profile). Its result
retains actual acknowledged counts, finite-stop reason, cleanup and incomplete
sustained-media status. It must not be reported as a full sustained pass. Alex's
picture/listening acceptance and actual YouTube playback remain separate.

The CI adapter entrypoint deliberately uses self-contained units only. Existing
private actual-scene fixture tests are retained locally and are not represented
as portable CI passes. Required CI also exercises the real PyAV packet-copy
boundary entirely in memory, without production credentials or network access.
