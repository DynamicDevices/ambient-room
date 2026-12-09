# Ambient Room — After Hours

An original pixel-art workshop rendered live on the server as H.264 video, plus a photo-referenced interactive 3D room. Change the fairy lights, switch the weather, wake the cat, or explore the 3D model.

This is a **local-only prototype**: no public broadcast, cloud account, chat integration, Home Assistant or CheerLights connection. The 2D video is silent; the 3D page has an optional original browser-synthesised soundtrack. Briar helped build this.

## Run

Requirements: Node.js 22 or newer and FFmpeg with the `libx264` encoder (for example Debian's FFmpeg package).

```sh
npm ci
npm test
npm start
```

Open <http://127.0.0.1:8787>. Allow about five seconds for video startup. Controls appear in the video after a few seconds of HLS buffering. Stop with Ctrl+C. The service automatically stops after 24 hours; `STOP_AT` can specify an earlier ISO timestamp. `PORT` defaults to 8787. The service deliberately binds only to loopback and rejects cross-origin controls. Do not expose it publicly without adding appropriate access controls, rate limits and operational hardening.

If the feed fails, open the mechanics section and choose **Reload video**. If the encoder has stopped, inspect the server terminal and restart the server. An occupied port or unavailable FFmpeg is an error, not a working stream.

## Interactive 3D experiment

Open <http://127.0.0.1:8787/explore/> for a photo-referenced 3D interpretation of Alex's room: bay window and vertical blinds, radiator, sofa, curved lamp, work desk, office chair, equipment shelves and white table. Geometry and hidden surfaces are approximate, not a photogrammetry scan. Reference photos and their metadata are kept outside the repository and are not served. Screens use invented graphics, not the photographed contents.

Drag/scroll to orbit and zoom the dollhouse view, or select **Look around** for a fixed viewpoint inside the room. Camera buttons and arrow keys provide alternatives to mouse gestures. Lighting, monitor and time-of-day controls are simulations only; Home Assistant is not connected.

**Play the tune** starts an original, procedurally synthesised 72 BPM sketch after a user click. It is local Web Audio playback, not audio muxed into the HLS stream and not a third-party recording. Audio starts off. Three.js renders this experiment in the browser; it is not yet a server-rendered 360-degree video or YouTube broadcast. The existing 2D HLS stream remains at the root URL.

The build bundles pinned three.js and OrbitControls locally using esbuild; no CDN is contacted. Three.js is MIT-licensed; see the served third-party notices. WebGL support is required. The source, model and procedural composition are GPL-3.0-or-later, with the same P0 h/t to Hans.

## 2D video mechanics

`scene.mjs` draws a deterministic 640×360 scene with `@napi-rs/canvas` at 20 fps. `server.mjs` pipes RGBA frames into FFmpeg, which upscales with nearest-neighbour filtering to 1280×720 and software-encodes H.264. One-second HLS segments live in a temporary directory, with a rolling playlist; temporary output is removed on normal shutdown. An abrupt crash can leave that named temporary directory behind. The browser uses locally served hls.js (or native HLS) to play the video. No CDN requests or third-party media are needed.

The 1 Mbps target is not a guaranteed measured bitrate. `/api/state` reports recent encoded segment bitrate, generated frame rate and skipped ticks. Audio, platform ingestion and public distribution are not implemented. HLS demonstrates server-side video generation; a YouTube/Twitch publisher would use a separate RTMP/RTMPS output. The public platforms would handle viewer fan-out, not this development HTTP server.

## Licence and credits

**P0: every project using this as a baseline must carry forward an explicit h/t to Hans Scharler.** See [ATTRIBUTION.md](ATTRIBUTION.md) and [project instructions](AGENTS.md). Keep the credit in the derivative's README/credits and audience-facing page or stream.

The reusable project-local [ambient-rooms skill](.agents/skills/ambient-rooms/SKILL.md) describes scene creation, live rendering, validation, private photo references and attribution propagation. It is not globally installed and copying it alone does not install a renderer.

Original code and artwork: Copyright (C) 2026 Alex J Lennon. Licensed under **GNU GPL version 3 or, at your option, any later version** (`GPL-3.0-or-later`). See [LICENSE](LICENSE). No warranty.

Inspired by **Hans Scharler's [CheerLights Live / Dial-Up Dusk](https://cheerlights.com/live/)** and his [technical write-up](https://nothans.com/cheerlights-lofi-live-stream). His combination of a quiet animated room, audience interaction and live server-side rendering prompted this experiment. Hans is not affiliated with this project. No Hans/CheerLights source code, artwork, recordings or music has been copied into this prototype; this licence does not claim rights over his work or branding.

Third-party packages keep their own licences: `@napi-rs/canvas` (MIT), hls.js (Apache-2.0). Their notices are included in their installed distributions. FFmpeg is an external system dependency with its own build-dependent licensing, including GPL implications for libx264-enabled builds; it is not redistributed here.

Assisted-by: Briar
