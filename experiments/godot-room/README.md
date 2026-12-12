# Godot comparison

Original synthetic scene for Alex's requested Godot comparison: a bare-seat
couch, shadow-casting lamp toggled every five simulation seconds, and a falling
ball with actual rigid-body collision/restitution. This is not a household feed,
the complete room, a migration decision, or an approved streaming replacement.

Use the approved, digest-verified Godot 4.8 standard executable with existing
Xvfb/Mesa for a software-rendering comparison. Run only through the approved
isolated harness, preserving two CPUs, 512MiB/swap0, TasksMax32 and 90s lifetime.
Do not install system packages or relax isolation to make it work.

The engine arguments for an offline movie are `--path PATH --rendering-method
gl_compatibility --rendering-driver opengl3 --audio-driver Dummy --write-movie
OUTPUT.avi --fixed-fps 20 --quit-after 400`. A real X11 display is required;
`--headless` uses a dummy display and is not rendered-output acceptance.
All outputs and imports must stay outside the source checkout or in ignored
invocation-owned directories. A movie-writing test does not qualify a continuous
frame-delivery/encoding path or full-room/360 performance.

## First measured result — 12 December 2026

The software-rendered scene works, but does not yet meet the streaming target.
Under two-CPU affinity/quota,512MiB/swap0/TasksMax32, the improved run generated
240frames at1920x1080 in27.38seconds (about8.8fps). Peak memory was321MiB,
peak tasks17, and memory/task-limit events were zero. The movie declares20fps
playback; that is not its generation speed. Lamp switches were observed at
frames101/201; the ball bounced under the physics engine.

Use `LP_NUM_THREADS=2`, `GALLIUM_DRIVER=llvmpipe`, `LIBGL_ALWAYS_SOFTWARE=1`
and the explicit two-worker pool in this project. A default worker pool with
two llvmpipe workers aborted before scene startup; do not raise TasksMax to
mask that failure. Smaller shadow maps improved the initial working result
(34.49seconds) but did not establish realtime performance. No container, audio,
360view or continuous encoded-stream qualification is claimed.

`capture.py` checks the actual cgroup before starting, retains the engine log
and refuses missing scene/lamp/physics evidence even when Godot exits zero.
It must run inside the separately approved system-managed sandbox; it does not
create that sandbox or grant execution authority. No switch from Rust is made.

Project code: GPL-3.0-or-later, copyright 2026 Alex J Lennon. Assisted-by: Briar.
Godot is separately MIT-licensed; retain its bundled notices and upstream
`LICENSE.txt` and `COPYRIGHT.txt` when redistributing the engine.

h/t Hans Scharler — inspired by [CheerLights Live / Dial-Up Dusk](https://cheerlights.com/live/).
