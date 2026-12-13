# Ambient Room — After Hours

An original pixel-art workshop rendered live on the server as H.264 video, plus a photo-referenced interactive 3D room. Change the fairy lights, switch the weather, wake the cat, or explore the 3D model.

The web services are **loopback-only prototypes**. A separate lightweight-container sender has been used for an unlisted YouTube 360° trial with original music. Home Assistant state discovery has been tested read-only, but the room does not yet follow physical devices. There is no viewer-to-home control, chat integration or CheerLights connection. Briar helped build this.

## Run

Requirements: Node.js 22 or newer and FFmpeg with the `libx264` encoder (for example Debian's FFmpeg package).

```sh
npm ci
npm test
npm start
```

Open <http://127.0.0.1:8787>. Allow about five seconds for video startup. Controls appear in the video after a few seconds of HLS buffering. Stop with Ctrl+C. The service automatically stops after 24 hours; `STOP_AT` can specify an earlier ISO timestamp. `PORT` defaults to 8787. The service deliberately binds only to loopback and rejects cross-origin controls. Do not expose it publicly without adding appropriate access controls, rate limits and operational hardening.

If the feed fails, open the mechanics section and choose **Reload video**. If the encoder has stopped, inspect the server terminal and restart the server. An occupied port or unavailable FFmpeg is an error, not a working stream.

To include the original 72 BPM composition in the 2D video itself, start with `STREAM_AUDIO=1 npm start`. The server synthesises a repeating PCM soundtrack from the same score as the interactive page and encodes it as 128 kbps AAC alongside H.264. No microphone, external recordings or music service is used. It stays silent by default. The soundtrack file is private temporary output and is removed with the video segments on normal shutdown. This is audio preparation for broadcasting, not a YouTube connection.

## Interactive 3D experiment

The next stage is tracked in [the configurable digital-twin plan](docs/DIGITAL-TWIN-PLAN.md):
four independent light groups, two monitor surfaces, weather/daylight, printer
activity, Panda and heating, with a future read-only MQTT connection to HA.
The local implementation adds a validated preview-state model, four independent
light controls, two independent monitor toggles and editable furniture anchors.
It includes separate working/guest seating, an L-shaped workshop and printer
wardrobe. Proportions still need visual review; monitor content and real MQTT
integration are not implemented. This does not change the live YouTube sender.

Open <http://127.0.0.1:8787/explore/> for a photo-referenced 3D interpretation of Alex's room: bay window and vertical blinds, radiator, sofa, curved lamp, work desk, office chair, equipment shelves and white table. Geometry and hidden surfaces are approximate, not a photogrammetry scan. Reference photos and their metadata are kept outside the repository and are not served. Screens use invented graphics, not the photographed contents.

Drag/scroll to orbit and zoom the dollhouse view, or select **Look around** for a fixed viewpoint inside the room. Camera buttons and arrow keys provide alternatives to mouse gestures. Lighting, monitor and time-of-day controls are simulations only; Home Assistant is not connected.

**Play the tune** starts an original, procedurally synthesised 72 BPM sketch after a user click. It is local Web Audio playback, not audio muxed into the HLS stream and not a third-party recording. Audio starts off. Three.js renders this experiment in the browser; it is not yet a server-rendered 360-degree video or YouTube broadcast. The existing 2D HLS stream remains at the root URL.

The build bundles pinned three.js and OrbitControls locally using esbuild; no CDN is contacted. Three.js is MIT-licensed; see the served third-party notices. WebGL support is required. The source, model and procedural composition are GPL-3.0-or-later, with the same P0 h/t to Hans.

## Local spherical-video trial

There is now a separate local 360-degree video player at <http://127.0.0.1:8788/> when started below. Choose **Enter the room · play music**, then drag or use the directional buttons/arrow keys. The video contains our original composition, not a third-party recording. Hans's credit remains visible in the player.

The capture renders six cube-camera views of the actual Three.js scene and maps them to a complete longitude/latitude frame, including a ceiling and floor. This trial encodes a **static** spherical room as 2560×1440 H.264 at 20 fps with 48 kHz AAC audio. It is not live room-state animation, Home Assistant integration or a YouTube broadcast. The MP4 has equirectangular pixels but no automatic spherical-player metadata; the local player explicitly maps it onto a sphere. YouTube live requires its separate 360 setting and real playback validation.

With the original service running on port 8787, and within your approved development window:

```sh
npm run render:panorama
npm run encode:trial
STOP_AT='your-approved-future-ISO-timestamp' npm run trial
```

Replace the placeholder with your actual deadline. The renderer uses a fresh, credential-free headless Chrome profile with its default sandbox retained. Generated files stay in ignored `artifacts/`. Encoding refuses to overwrite an existing trial; choose deliberate artifact retention/removal before re-encoding. Stop the viewer with Ctrl+C; it also stops at `STOP_AT`. The original room service stays separate.

## 2D encoder details

`scene.mjs` draws a deterministic 640×360 scene with `@napi-rs/canvas` at 20 fps. `server.mjs` pipes RGBA frames into FFmpeg, which upscales with nearest-neighbour filtering to 1280×720 and software-encodes H.264. One-second HLS segments live in a temporary directory, with a rolling playlist; temporary output is removed on normal shutdown. An abrupt crash can leave that named temporary directory behind. The browser uses locally served hls.js (or native HLS) to play the video. No CDN requests or third-party media are needed.

The 1 Mbps video target is not a guaranteed measured bitrate; optional audio adds a 128 kbps encoding target plus container overhead. `/api/state` reports recent encoded segment bitrate, generated frame rate and skipped ticks. HLS demonstrates server-side video/audio generation. The separate RTMPS sender below handles platform ingestion; YouTube handles viewer fan-out, not this development HTTP server.

## Lightweight YouTube trial

`scripts/guest/stream-room.py` paces and repeats pre-encoded H.264/AAC packets to YouTube over verified RTMPS. The guest needs Python/PyAV, FFmpeg for diagnostics, CA certificates and nftables—not Chrome, a GPU or a full desktop. This is a static spherical video loop, not a live Home Assistant digital twin.

The guest templates are examples, not an unattended installer: select the approved network/resolvers, dedicated non-root user, media location, encrypted credential delivery and independent stop deadlines before use. Their fixed trial dates deliberately do not renew themselves. Do not copy a privileged vault token into a guest or put a stream key in a URL argument, log or source file. Host-key systemd credential encryption on an unencrypted disk does not protect against guest-root or full-disk compromise.

See the project-local [streaming guide](.agents/skills/ambient-rooms/references/lightweight-youtube-streaming.md), [audio and live-validation lessons](.agents/skills/ambient-rooms/references/audio-and-live-validation.md), and [read-only digital-twin design](.agents/skills/ambient-rooms/references/digital-twin-state.md). The trial demonstrated actual YouTube playback, listener-confirmed audio and drag-to-look-around. A low-bitrate warning on the highly compressible static picture remains unresolved. Personal reference photos, stream credentials and private deployment records are not included.

For an optional original synth-metal experiment, `node scripts/encode-metal-trial.mjs` preserves the video and generates new music in ignored `artifacts/`. Preview before broadcasting: the initial double-kick version was much more intense than the desired ambient mood. The gentle score remains the default.

## Licence and credits

**P0: every project using this as a baseline must carry forward an explicit h/t to Hans Scharler.** See [ATTRIBUTION.md](ATTRIBUTION.md) and [project instructions](AGENTS.md). Keep the credit in the derivative's README/credits and audience-facing page or stream.

The reusable project-local [ambient-rooms skill](.agents/skills/ambient-rooms/SKILL.md) describes scene creation, live rendering, validation, private photo references and attribution propagation. It is not globally installed and copying it alone does not install a renderer.

Original code and artwork: Copyright (C) 2026 Alex J Lennon. Licensed under **GNU GPL version 3 or, at your option, any later version** (`GPL-3.0-or-later`). See [LICENSE](LICENSE). No warranty.

Inspired by **Hans Scharler's [CheerLights Live / Dial-Up Dusk](https://cheerlights.com/live/)** and his [technical write-up](https://nothans.com/cheerlights-lofi-live-stream). His combination of a quiet animated room, audience interaction and live server-side rendering prompted this experiment. Hans is not affiliated with this project. No Hans/CheerLights source code, artwork, recordings or music has been copied into this prototype; this licence does not claim rights over his work or branding.

Third-party packages keep their own licences: `@napi-rs/canvas` (MIT), hls.js (Apache-2.0). Their notices are included in their installed distributions. FFmpeg is an external system dependency with its own build-dependent licensing, including GPL implications for libx264-enabled builds; it is not redistributed here.

Assisted-by: Briar

The Digital Twins server also uses the MIT-licensed Auth0 server SDK, openid-client, oauth4webapi and jose. Their notices are included in the generated Digital Twins `THIRD_PARTY_NOTICES.txt` and corresponding-source package.
