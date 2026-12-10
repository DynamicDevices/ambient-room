# YouTube: use1080p Ultra-low latency

Alex selected and accepted this mode after the9December2026 trial. Keep360°
look-around, original gentle music, the existing Home Assistant tall-lamp state
connection and audience-facing h/t to Hans Scharler's CheerLights Live /
Dial-Up Dusk. This is original room artwork, not a camera feed. Preserve
GPL-3.0-or-later and Assisted-by: Briar notices.

Use1920×1080 at20fps, H264 with zero-latency tuning and no B-frames, original
AAC, verified RTMPS and YouTube **Ultra-low latency**. Studio explicitly excludes
1440p/4K from this mode.360° was accepted and actual1920×1080 playback worked;
the player displayed@30 despite the qualified sender being20fps. Lower source
resolution makes panoramic detail softer. Do not silently restore1440p while
claiming Ultra-low or change the approved resolution again.

One finite lamp test showed the last on screenshot starting2.410s and the first
off screenshot completing3.257s after the local SSH/API request. The conservative
observed transition interval is2.410–3.257s, including request delivery, HA,
encoding, YouTube and screenshot capture. YouTube reported2.42s live latency.
Earlier Low-latency playback was about6seconds. These are finite observations,
not an instantaneous-response or percentile guarantee. HA state is not an
independent physical bulb sensor. The lamp was restored to its initial on state
and verified by an additional exact state read.

Run **one encoder**, using the qualified1080p adaptation in the main service.
Do not run a comparison sender alongside it: the parallel test made the main
sender exceed its two-second backlog safety limit. Both processes initially
appeared healthy and finite offline qualification passed; that did not establish
sustained concurrent headroom. The second sender was stopped, its short event
ended, and the original sender was restored before the single-sender cutover.
The exact underlying contention was not independently isolated; do not claim
CPU alone was proven responsible or remove the lag guard to hide backlog.

The adaptation uniformly resizes all four pre-rendered on/off/unknown/unavailable
compositions once at startup and copies the original AAC packets. It retains
the qualified MQTT subscription,90-second freshness, TLS and bounded pacing.
Only the existing tall lamp is wired to HA; this change does not add other
lights, heating, printers, pets or viewer-to-home control.

The30-ultra-low.conf main-service drop-in selects the existing encrypted
dedicated key and1080p wrapper, preserving CPU/RAM limits and all existing
isolation/network controls. Keep the second trial service inactive. Retain the
original configuration/key for recovery; an ended YouTube event cannot resume.
Changing latency on an already-live event requires a new event and viewer link.
Keep agreed shutdowns; choosing this default does not authorise24/7 operation.

Validate the actual delivery: one running sender, real encoded frame startup,
correct channel/unlisted event, Ultra-low selected,360 enabled, actual viewer
dimensions/movement/live-edge statistics, visible lamp state and listener audio
confirmation. A configured radio button, successful encoder or non-muted AAC
does not alone prove every audience-facing property. Keep operational IDs,
credentials, private evidence and household reference photos out of public docs.
