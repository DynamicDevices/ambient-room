# Private Cloudflare preview

The shared preview is designed for `ambient.dynamicdevices.co.uk`, not as a
tunnel into a laptop, container or Home Assistant. The Worker serves an explicit
asset list and the existing, fixed public CheerLights feed. Scene switches stay
inside each visitor's browser; they do not operate household devices.

Cloudflare Access must protect the entire hostname with its existing email
one-time-code provider and exactly the four addresses Alex selected. Keep the
allowlist, account credentials and deployment settings private. Do not copy the
ConnectAssist application's public-path bypasses into this application.

The Worker independently verifies the Access JWT signature, issuer, application
audience, time claims, application-token type and exact email. Missing settings
fail closed. Assets and CheerLights are behind that same check. Disable
`workers.dev` and version-preview URLs, and reject alternate hostnames in code.
Responses are private/no-store and unsupported methods and paths are rejected.

## Build and acceptance

Use the pinned dependencies in the lockfile. Run `npm test` and create the
allowlisted package with `scripts/build-cloudflare-preview.mjs`, passing a
private JSON settings file containing `ACCESS_ISSUER`, `ACCESS_AUD` and the
JSON-string `ACCESS_EMAILS`. This creates a fresh directory under ignored
`artifacts/`, a private Wrangler configuration and an integrity manifest.

The package contains original procedural geometry, the browser bundle, CSS,
licensing/notices and a corresponding-source download. It never includes photo
originals, deployment settings or a repository-wide archive. Changes to private
settings require valid authority; a build script is not permission to deploy.

`scripts/check-cloudflare-preview.mjs ASSET_DIRECTORY` checks the packaged scene
in isolated Brave using a short-lived synthetic JWT and a loopback-only fixture.
It is not a real Cloudflare sign-in or evidence that the remote gate is correct.

Before handover, independently read back the exact Access application, its OTP
provider and four-email policy, check unauthenticated/forged-session denial for
the HTML, JS, source download and API, and confirm alternate endpoints are
disabled. An actual authorised sign-in still requires a real email code; do not
trigger codes for other people or claim that a fixture tested their mailboxes.

Local self-review, when specifically authorised, must be labelled honestly and
record candidate hashes, findings, dispositions, tests and remaining limitations.
It is not independent security review. Keep existing service shutdown deadlines
and do not change unrelated Cloudflare sites, providers or policies.

For rollback, disable the new route before removing its Access protection.
Reconcile partial writes and concurrent changes before retrying or deleting
operation-owned resources. Never open access just to make a test pass.

h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk:
https://cheerlights.com/live/. GPL-3.0-or-later. Assisted-by: Briar.
