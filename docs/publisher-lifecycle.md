# Persistent room-state publication

Alex requested that lamp publication continue reliably without a publisher
cutoff. The ongoing observation service and optional YouTube sender should have
separate lifecycles. The permanent legacy lamp path is now installed and verified;
the full-room publisher remains a separate, uninstalled source candidate.

`scripts/ha_room_publisher.py` now supports explicit permanent output:

- `build_persistent_lamp_publisher(confirmed_binding)` generates the existing
  lamp-only wire format for the accepted baseline subscriber.
- `build_publisher(confirmed_bindings, persistent=True)` generates the full-room
  contract with no calendar cutoff. All seventeen topics and source-binding
  validation remain unchanged; CheerLights remains a separate fixed-feed path.
- Existing bounded trials still require an explicit UTC cutoff and recheck it
  before every send. Omitting both lifecycle choices fails closed. A permanent
  request combined with a trial cutoff is rejected rather than silently ignored.

Do not install both publishers: their tall-lamp topics overlap while their wire
formats differ. A full-room cutover must select the matching publisher and reader
together. The lamp candidate preserves the existing automation ID for an owned
section update, not an additional competing automation.

## Reliability without immortal state

Both candidates publish on HA startup, source-state change, thirty-second refresh
and HA MQTT online notification. A bounded queued run reads current values at
action execution, rather than replaying a trigger snapshot. Publications remain
QoS1 and retained, with no physical device commands.

No calendar cutoff does not mean observations last forever. Full-room records
still expire after ninety seconds. The lamp receiver independently limits age
to ninety seconds. Disconnected or expired data remains unknown; reconnecting
must resynchronise. Unknown and unavailable do not become observed off.

Six new tests cover explicit lifecycle selection, exact-topic/publication-only
output, refreshed current observations, stale rejection, legacy lamp-reader
compatibility, invalid state and confirmed-source requirements. Ten pre-existing
publisher tests pass unchanged. One initial freshness test incorrectly asked
the wire validator to reject age; the corrected test exercises the actual
receiver's expiry and rejection behaviour. No live retry, uptime or delivery
claim follows from those tests.

## Permanent legacy lamp deployment — 10 December 2026

An independently verified, project-specific signed lifecycle amendment approved
the following changes after an explicit before/after security review:

1. Replaced only the existing owned HA lamp automation with the legacy-compatible
   permanent publisher. The running HA server validated its blocks, template and
   complete configuration; sixteen unrelated automations were preserved.
2. Enabled the dedicated broker at boot, removed its elapsed runtime cutoff and
   added restart-on-failure with five-second backoff. Its existing firewall must
   start first. Its service identity, resource caps and isolation remain intact.
3. Removed only the container's trial shutdown timer and enabled container boot
   startup. YouTube and the optional web relay are not automatically started.
   This wiring was inspected, not proven by a reboot.
4. Added a project-only host issuer: root-only CA custody, a daily renewal timer,
   ninety-day server certificates renewed when fewer than thirty days remain,
   and a ten-year same-key project CA certificate. The guest keeps its existing
   server key; the CA key never enters the guest. The issuer pins that server's
   public key and constructs fixed certificate constraints rather than trusting
   requested extensions. CA rotation remains explicit maintenance work.

The host CA copy is a deliberate security tradeoff, not a free reliability win:
host root compromise gains project trust-signing power. No global trust store,
network rule, audience or credential privilege was expanded. Renewal errors fail
closed; a prolonged outage can still require repair. A supported Mosquitto HUP
reload accepted the renewed certificate without stopping the running encoder.

Actual validation received a fresh HA observation through verified TLS using the
accepted frozen lamp subscriber under the existing reader identity. Positive DNS
and IP checks and negative wrong-name/untrusted-CA checks passed. The running
encoder logged the lamp as on, retaining its original process. Saved firewall
and ACL hashes and all three runtime default-drop chains were unchanged.

YouTube still reports Excellent in Studio preview, not a public broadcast. Its
browser preview may be behind the live edge; audience latency/audio acceptance
is not proved. Website access and YouTube retain their separate trial cutoffs.
This amendment makes the installed backend persistent; it does not extend an
agent's deployment authority, enable physical controls or authorize monitoring.
The full-room cutover and unrelated-topic reader-delivery denial remain open.

GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk:
https://cheerlights.com/live/
