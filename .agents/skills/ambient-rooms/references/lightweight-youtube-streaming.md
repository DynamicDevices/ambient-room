# Lightweight ambient-room streaming to YouTube

SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.

Retain the baseline's h/t to Hans Scharler, inspired by CheerLights Live /
Dial-Up Dusk: https://cheerlights.com/live/. Include it in project credits and
the audience-facing stream description or visible stream credit. No Hans code,
artwork or recordings are bundled here. Attribution does not license music.

## Choose the inexpensive first pipeline

Render the room and original/licensed music outside the guest, encode once,
then pace and loop those packets into YouTube RTMPS. The guest does not need
Chrome, Node.js, a GPU or a full desktop for this pipeline. A spherical video
can support viewer-controlled look-around when YouTube's 360 setting is enabled;
it is not a navigable game or an updated Home Assistant scene.

Do not present a short static room loop as live room-state animation. Dynamic
lights, weather or sensors require a later authorised renderer/state pipeline.

## Runtime dependencies

On Ubuntu 24.04, explicitly request these packages and resolve their transitive
dependencies from authenticated distribution repositories:

| Package | Purpose |
| --- | --- |
| `ffmpeg` | Media inspection, encoding when needed, and finite decode tests. |
| `python3-av` | Python/PyAV packet remuxing without putting a stream URL/key in process arguments. Includes its Python runtime dependencies. |
| `ca-certificates` | Trust roots for verified TLS to the RTMPS endpoint. |
| `nftables` | Guest network restrictions; package installation alone is not an active firewall. |

The base OS supplies systemd, account-management and other supporting utilities.
Create a dedicated non-root service user and an appropriately hardened systemd
unit; those are configuration, not extra audio/video packages. Do not assume
FFmpeg/PyAV verifies TLS by default: explicitly configure and test certificate
and hostname verification in the actual streaming implementation.

The baseline's `scripts/build-guest-bundle.mjs` stages authenticated Noble
updates and these dependencies without installing them on the workstation.
`artifacts/guest-bundle/profile.json` records exact archive hashes, versions,
sizes, source repositories and source-image identity. The script and bundle
are baseline project assets, not installed by copying this skill. Re-resolve
when needed for a new base or changed advisories; do not hard-code this trial's
package versions into future deployments or claim a hash is a CVE verdict.

## Offline provisioning

1. Verify the approved target, live authority, exact base, unprivileged mode,
   resource limits and isolation. Keep other guests and host policy unchanged.
2. Verify staged manifest and every archive checksum before and after transfer.
   Match the guest's initial dpkg status to the resolution input. Transfer no
   workstation credentials, private reference photos or household screenshots.
3. Boot without a NIC. Arm the agreed host-side shutdown before leaving a trial
   running. Confirm the real init process and network state once after startup.
   A generic Proxmox nesting warning is not justification to enable nesting.
4. Prevent package-triggered services during provisioning using an inspected
   `policy-rc.d` returning 101. The baseline has `scripts/guest/policy-rc.d`.
   Do not overwrite an existing policy without reviewing its ownership/purpose.
5. Simulate installation of exact local archives with no downloads or recommends.
   Reject unexpected removals or unmanifested packages. Ubuntu's base can include
   the `ssh` metapackage, `openssh-server` and `openssh-sftp-server`: exclude all
   three from the install list and explicitly remove them when disabling SSH.
   Excluding only the server archives can leave `ssh` requesting them again.
6. Install the reviewed plan offline with bounded execution and retained logs.
   APT's `--no-download` can reject even local archives: use a no-network guest
   and a verified local-archive plan rather than weakening source authentication.
   Check dpkg consistency, exact installed versions, FFmpeg/PyAV imports and
   actual media decoding. Package installation is not broadcast acceptance.
7. Remove usable inherited login methods, create the dedicated service user,
   and verify no unwanted listeners before adding networking. Removing an SSH
   package does not prove its existing systemd socket stopped: stop/mask the
   unwanted SSH service/socket explicitly and verify listeners. Inspect inherited
   mail services too; this workload does not need a local SMTP listener. Limit
   these changes to the new guest, never the management host. Do not weaken
   LXC isolation to accommodate incompatible inner systemd hardening options.

## Separate configuration before transmission

Network: deny unsolicited inbound traffic and restrict egress to the required
DNS and YouTube RTMPS destinations. Remove bootstrap exceptions. Verify the
rules actually enforce both IPv4 and IPv6; do not rely on a disabled host firewall.

Credentials: use the host-approved single-item capture/storage route and the
separately approved per-instance key. Keep it out of source, logs, screenshots,
chat and process arguments. Do not copy workstation vault/machine tokens into
the guest. Use approved encrypted-at-rest delivery and bounded service access.
PyAV's in-memory URL handling does not itself solve credential storage or logging.

Player: verify H.264/AAC compatibility, dimensions, frame rate, audio levels,
real-time pacing, timestamp continuity across loops and a clean finite stop.
Do not claim the streaming driver exists or is validated just because its
dependencies are installed.

When a sender fails its real-time lag guard, distinguish encoding delay from
transmission delay. A synchronous mux/write can block on the receiver or
network and trip the same wall-clock guard. A finite credential-free offline
encode under the actual guest CPU/memory limits can test the encoding path,
but passing it does not prove sustained live pacing or identify the network as
the cause. Preserve the guard; do not loosen it or retry an ended event to
make a failure disappear. Report source-hash mismatches by filename before
launching a diagnostic, rather than using an unlabelled assertion.
If adding timing diagnostics, retain bounded numeric timings and fixed phase
names only; never log the output target, callable arguments or exception text.
The slowest measured call in an interval is evidence, not proof it caused all
accumulated lag. Keep successful checks silent and test that the original stop
threshold, cleanup and credential-redaction behaviour remain intact.

Distinguish guest CPU assignment from a service CPU quota: a two-vCPU guest may
still restrict its encoder to one CPU. Do not infer a duplicate container, change
limits or remove a quota from that observation; apply the host's approval rules.
Keep the real stream and preview tied to the same admitted scene/state contract,
without introducing a second runtime browser or duplicate observation lifecycle.

Capture exact unit cgroup counters before its last process exits. An empty
ControlGroup is not the root cgroup, and post-exit systemd MemoryPeak can be
misleading. Check memory.events, CPU throttling, actual decoded frame motion,
AAC timestamps and nonzero audio, not just exit status. Finishing a short clip
near a lag/memory ceiling does not prove sustained real-time operation. A
profiled failure may include profiling overhead; never label it a throughput
comparison. Correct a named cause before the next finite qualification attempt.

When repeated expansion and pipe transfers dominate, native decompression can
keep compressed motion blocks compact until composition. Retain parent source,
geometry, regular-file, length and compressed-hash admission; bound native
expansion from validated geometry and reject malformed blocks/nonfinite data
before committing output. Preserve correction order, immutable generations,
abort/close handling and an explicit comparison reference. Prove actual frame
equality and rerun the real codec path; fewer copies alone prove no speedup.

For saved corrected-scene captures, pass their exact pinned bundle through
each compiler/checker rather than overwriting the frozen served bundle or
bypassing a source mismatch. Verify actual regular-file bytes at every capture
admission; preserve the default source check. Keep a complete fixed motion plan
and exact reference/capture digests across bounded checkpoint/resume batches.
Completed captures, compiled reference coefficients and partial motion packs
are different stages; none alone proves native/current-room/live acceptance.

YouTube: verify the exact authorised channel and separate test event, unlisted
visibility, 360 configuration, original/licensed music and Hans credit. Preserve
browser action-time confirmations. Never overwrite an existing public event.
Follow the user's browser choice; for Alex this is external Brave only unless
he explicitly chooses another browser. Ask him to resolve authentication there.

Before transmission, pass applicable review/security gates and arm independent
workload and host shutdown by the trial expiry. Validate encoder startup once,
then actual YouTube playback with sound and look-around. Check finite resource
usage and permitted restart/recovery. Record remaining gaps plainly. No automatic
polling, recurring monitoring, source publication or ongoing broadcast is implied.

Keep deployment addresses, CT IDs, approval receipts, account identifiers and
progress in the destination project's status record, not in this reusable skill.

For practical bitrate, soundtrack preview/rollback, evolving Studio key controls
and real listener acceptance, see [audio and live validation](audio-and-live-validation.md).
For a state-driven lamp over a fixed background rather than a finished video
loop, see [digital-twin state](digital-twin-state.md). These are later scoped
steps, not permission to connect a household device or alter an active broadcast.
