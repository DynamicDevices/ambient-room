# Audio choices and live-stream acceptance

SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
h/t Hans Scharler — ambient-room inspiration: https://cheerlights.com/live/

## Audio should fit the room

Default to gentle original music or silence. A request to try a genre is not a
precise loudness, tempo or intensity specification. For metal in particular,
fast double-kick drums, hard distortion and continuous palm-muted riffs can be
much more aggressive than the listener intended. Offer a brief local preview
before replacing a pleasant active soundtrack. Change only after acceptance;
do not iterate intrusive genre experiments on an audience without agreement.

Use original procedural composition or independently verified broadcast rights.
An artist credit, purchase or streaming subscription does not grant YouTube
livestream rights. Never promise that a licensed/original track cannot receive
an automated copyright claim. A named commercial recording remains excluded
until its required permission is established.

The baseline provides soundtrack.mjs / public/room-score.js for a shared gentle
score and soundtrack-metal.mjs for an experimental original synth-metal score.
The latter is synthetic instrumentation, not a recorded guitar performance.
These are project assets, not installed by copying this skill.

## Validate and preserve rollback

- Test deterministic PCM generation, intended duration/rate/channels, non-silent
  output, headroom and the loop seam. Check the encoded AAC too: encoding can
  introduce peak overshoot. Sample-peak checks are not a full true-peak or
  perceived-loudness measurement, and fading to zero does not prove a musical
  phrase joins naturally.
- Remux the unchanged video with new audio when changing music only. Verify
  identical video packet hashes, actual codecs/duration and complete decoding.
- Keep the known-good media separately. Transfer only the candidate, compare
  hashes on the destination and preserve credential confinement/non-root service
  settings. A media swap must not change the credential or firewall policy.
- Under live authorised scope, stop the sender, atomically select the verified
  candidate and restart once. Perform bounded startup/reconnection validation.
  Brief interruption and YouTube buffering are possible; automatic platform
  ending settings can affect recovery. Never assume a reconnect resumes an
  event which YouTube has already ended.
- On listener rejection, restore the known-good soundtrack promptly. Do not
  substitute another unsolicited experiment. Record the actual preference.

## Prove the audience result

Sender running, TCP established, Studio ingestion and audience playback are
different milestones. Check the exact event/channel and unlisted/360 settings,
then an actual viewer with moving playback time and usable look-around. Obtain
the required action-time confirmation before publishing Go live. Verify the
Hans credit is audience-facing, not merely present in source.

An unmuted player, AAC track or successfully decoded file is not proof of audible
music. Ask the human listener to confirm when no supported audio observation is
available. Distinguish that confirmation from the agent's own verification.

Highly compressible static scenes can produce very low bitrate even at large
frame dimensions. YouTube may warn despite successful playback. Record the
actual warning and current platform recommendation; do not hard-code a universal
bitrate or blame the uplink without evidence. More bitrate cannot recreate
missing source detail. Any proposed constrained/constant-bitrate re-encode must
be tested for ingest quality and its increased upload cost. Encode offline if
the lightweight guest should continue packet-copy delivery.

Keep agreed shutdown timers and expiry intact. An unlisted link can be forwarded
and watched by anyone who receives it; it is not private access control. Tell
the user what is live, what remains unverified and when the trial will stop.

## Explain the current interface, not a remembered layout

Inspect the user's actual browser page before giving exact click instructions.
In one YouTube Studio layout, the selected key and Copy icon sit in the preview
header rather than under Stream settings. The overlapping-rectangles icon copies
the selected key; the circular arrow resets it. Other Copy buttons can instead
copy primary/backup ingestion URLs. Labels and positions can change.

Never reset/create a credential merely because the UI moved. Keep it concealed,
never inspect clipboard contents and never ask for it in chat. Start a masked
capture only when the user has located the right control and is ready. Respect
single-use approvals: reconcile ambiguous results through the supported
metadata-only route, preserve consumed receipts and obtain fresh coverage when
required. Never automatically replay a failed capture.
