# Offline dependency review — 9 December 2026

Reviewer: Briar, local self-review selected by Alex. This is not an independent
security review, a Preloop pass or a vulnerability-clean verdict.

## Scope
Reviewed scripts/build-guest-bundle.mjs, scripts/guest/policy-rc.d and the
project-local lightweight streaming guide. Private package/deployment manifests
and scanner receipts are retained separately; credentials and household
infrastructure details are not public artifacts.

## Evidence and findings
- Dependency resolution used isolated APT state, the approved base image's exact
  dpkg status and authenticated Ubuntu Noble sources, without host installation.
- The package manifest recorded exact archive names, versions, sizes and hashes.
  Archives matched on the workstation and again in the offline guest.
- The reviewed install plan performed 195 upgrades and 170 new installations,
  removing only the SSH metapackage, SSH server and SFTP server. Installed
  versions matched the reviewed plan; dpkg audit was clean.
- Excluding only SSH server archives left the SSH metapackage requesting them.
  Corrected by excluding/removing all three together.
- APT's no-download option rejected the staged local-archive plan. The corrected
  install used a physically networkless guest and the exact verified local paths;
  distribution signature verification was not weakened.
- Removing SSH packages left an inherited socket active. SSH service/socket and
  inherited SMTP services were explicitly stopped/masked; listeners checked.
- policy-rc.d blocks package-triggered services. Non-root PyAV import and a finite
  H.264/AAC encode passed. Offline dependencies alone were not treated as a stream.
- The skill retains the Hans h/t, GPLv3+, private-photo boundaries and separate
  authority for networking, credentials, publication and physical-device control.
- The updated managed skill scan completed: score5, two LOW findings, no
  suppressions. Both concern NOT LIMITED TO in the unchanged GPL warranty and
  liability clauses, not instructions. Manually reviewed and retained. The raw
  adoption recommendation needs-review is not hidden or relabelled as approval.

## Boundaries
The source firewall is now a documentation template with documentation-only
resolver addresses, not a copy of the active guest's network configuration.
No live firewall or guest isolation was changed for source publication.
Deployment-specific template attestation is retained privately, not published.
Package hashes authenticate identities, not CVE coverage or production safety.

Assisted-by: Briar
