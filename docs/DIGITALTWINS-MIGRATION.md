# Digital Sandbox migration candidate

## Directory and dedicated room

The candidate hostname is `sandbox.briar.codes`. Its public welcome directory
links to Alex's interactive room at `/rooms/alex/`, the existing old/new Polycam
scans, and the main site's avatar lab and Godot browser playground. The avatar
links do not grant avatar access. Only exact GET/HEAD requests for `/`,
`/index.html` and `/sandbox.css` use dedicated public showcase assets. The
welcome explains the existing experiments without loading personal media,
room scripts or feeds until a visitor enters a room. Alex explicitly approved
all three current room scenes and downloadable scan models as public on
16 December 2026. `cloudflare/room-visibility.mjs` is the explicit per-room
visibility contract, mirrored by the scan Worker; directory labels use that same
contract. Unknown resources fail closed, and explicitly private rooms still
require verified login and per-room permission. Alex's room is an approximate
photo-referenced model, not a measured scan. It shows clearly labelled demo
household state, not real presence, door, heating or other household observations.
Both real household WebSocket routes retain the original verified invitation gate.

Only the Auth0 sandbox wrapper maps the root to the directory. The legacy
`ambient.dynamicdevices.co.uk` entrypoint and its original access/trial behavior
are unchanged. `/explore/` and `/room3d.html` follow Alex's room visibility on the
new host. The generated room includes a return link to the directory. Both
directory assets and corresponding source are included in the frozen build.

Visitors can explore the guide before choosing authentication. Creating an
account, verifying email and receiving an invitation are separate steps; none
silently adds a viewer. There are no standalone account or rejection pages:
sign-in returns directly to the chosen experiment. The public welcome shows
Sign in or Signed in / Sign out in place. If a signed-in visitor cannot enter a
private experiment, the welcome explains missing email verification or invitation
inline. Signed-out guidance retains the chosen experiment in its sign-in link;
switching accounts currently completes secure logout at Briar home, after which
visitors choose their experiment again. Direct private
asset and API requests still fail closed; this does not grant access.
Legacy `/auth/account` links redirect home. Secure cross-host/provider logout
and private-tab/stream closure remain required, not cosmetic intermediate pages.
Ambient and projects derived from its baseline retain the P0 Hans credit in
README/credits and visibly in the experience. The separate Polycam project is
an explicit Alex-authorised exception: its `AGENTS.md` records Alex's exclusion
of Hans/CheerLights attribution on 13 December 2026. This is not a licence-header
inference or an agent-created exemption. Release acceptance must check Ambient's
visible h/t and preserve that specific Polycam exception. No new invitation-sending workflow, personal
media publication, marketing subscription or analytics is introduced.

The public allowlist has no prefix matching or arbitrary ASSETS fallback.
Host, lifetime and method checks still apply; query/identity headers do not
reach the asset binding. An upstream asset failure cannot redirect to a private
document. Guest public responses have no scripts, embedded media, provider requests
or session watchers. Signed-in welcome responses include the existing exact-hash
session/logout watcher and same-origin `/auth/session` checks, not private media.
Public room responses load only their enumerated rendering assets. A valid
optional session changes account controls, never public-room permission; invalid
sessions cannot block public viewing. Public room account watchers refresh the
selected room instead of evicting it to the directory after sign-out. Real
household feeds and designated private rooms retain their session/permission checks.
This source candidate is not deployed.

The private room's Sign out uses the existing exact-hash JavaScript handler.
Its native form submission remains blocked by the existing `form-action 'none'`
when that script cannot run; the interactive room itself also requires JavaScript.
No no-script sign-out fallback is claimed. Enabling native submission would
change this security control and needs separately approved posture coverage;
this candidate retains the control rather than silently relaxing it.

The public footer links to the existing public repository for source, licence,
credits and browser third-party notices, so those links do not force login.
Exact generated source and notice downloads for the public room are public too,
so recipients receive corresponding source and licence information. Public asset
binding requests explicitly use manual redirects, and any already-redirected
response is rejected, so a redirect cannot substitute a protected document.

The old `digitaltwins.briar.codes` origin is not accepted by this candidate's
cookie, logout or live-feed checks. Activation requires exact new callback,
allowed-origin/logout and Cloudflare/main release approval; changing these
source files does not activate the hostname. Inventory old DNS/routing before
any retirement, preserve active services and rollback needs, and remove only
exact approved unused entries. Keep private credential bindings out of source.

This candidate moves the ambient experience to `sandbox.briar.codes` with
Auth0 login. It does not deploy or retire the existing site. The companion
`DynamicDevices/polycam-rooms` candidate owns `/auth/*` and the two existing
polycam room paths. The two delivered geometry models are intentionally public;
keep original scans/photos and all unrelated assets private.

## Login and room access

Use a dedicated **Regular Web Application** in `briar.uk.auth0.com`, on Auth0
Free, with Google, GitHub and email/password connections. Configure exactly
`https://sandbox.briar.codes/auth/callback` as its callback and
`https://briar.codes/?signedout=1` as its logout return URL. Do not reuse the
telemetry client, its secret or its client-specific Action. Shared-connection
changes require coordination before activation. No paid Organizations or MFA
features are used by this code. Google social login alone does not establish
that Google enforced a passkey or MFA.

The Auth0 SDK handles authorization-code transactions and encrypted session
storage. Both Workers use the same dedicated application settings and session
secret, with host-only Secure/HttpOnly/SameSite=Lax cookies and a one-hour,
non-rolling session. Request only `openid profile email`; Auth0 holds the
registration profile. No automatic account linking or email-domain roles.

`DIGITALTWINS_ACCESS` accepts a private JSON object or its serialized JSON string, keyed by resource:
`ambient-room`, `alsoldroom`, `alsnewroom`. Existing room rules require
`visibility: "private"`, an empty `subjects` array and exactly seven unique,
lowercase `emails`. All present existing-room rules must contain the same list;
the ambient Worker requires `ambient-room`, and the scan Worker requires both
scan rules. The production list is copied privately from the existing approved
seven-viewer allowlist, never committed to source or served in assets.

Auth0 must supply a signed session with `email_verified: true` and an exact
case-insensitive match to an invited address. This admits an existing viewer on
their first Auth0 login without requiring a pre-existing user ID. Registration
outside the list grants no private access. This does not link or merge accounts,
trust client-supplied identity headers, or grant private avatar permissions.
Alex selected this invitation model on 13 December 2026 after the live tenant
showed only two registered accounts. All seven live invitations must be compared
before activation. No live membership changes are implied by this source.

## Deployment candidate

The ambient builder accepts `--room --digitaltwins` and a private settings file.
It outputs a separate allowlisted asset package, corresponding source, integrity
manifest and configuration for `digitaltwins-ambient`. The legacy mode remains
available. The new custom domain is `sandbox.briar.codes`; the companion
Worker's more-specific routes handle `/auth/*` and `/polycam/...`.

Generate `AUTH0_SESSION_SECRET` as 32 cryptographically random bytes encoded as
64 lowercase hex characters using the approved secret tooling; never print it.
Generate a separate `BRIAR_LOGOUT_SECRET` in the same format, shared with the main site and companion Worker.
Inject `AUTH0_CLIENT_SECRET`, `AUTH0_SESSION_SECRET`, `BRIAR_LOGOUT_SECRET` and `LAMP_PUBLISH_KEY` as
Worker secrets. Do not put them in Wrangler vars or the served source download.
The generated config contains `AUTH0_DOMAIN`, `AUTH0_CLIENT_ID`, the private
access policy and an explicit lifetime. Alex selected an ongoing private site:
set `DIGITALTWINS_LIFETIME` to `ongoing` and omit `DIGITALTWINS_STOP_AT`. A bounded
trial instead requires a future canonical UTC `DIGITALTWINS_STOP_AT`. Missing or
ambiguous configuration fails closed. Sessions and observations still expire;
the legacy host's trial cutoff is unchanged.

Human login does not authenticate the publisher. Its new endpoint is
`https://sandbox.briar.codes/state`, preserving the existing HMAC, bounded
body, freshness and replay checks. Changing the source publisher's endpoint and
any credentials requires its own exact resource coverage in the cutover plan.
The new Worker gets its own Durable Object namespace; a fresh namespace is not
proof of state migration. Preserve the old namespace and validate source
observations and ordering before switching viewers.

Keep `workers.dev` and preview URLs disabled. Assets always run through the
Worker. Preserve licensing, corresponding source and the visible Hans credit.

## Before production approval

1. Reconcile current live source/version, the authorized stop deadline, both old
   custom domains, polycam routes, DNS, whole-host Access policy, publisher and
   Durable Object ownership. Current repository source alone is not live proof.
2. Obtain genuine current-candidate Preloop review and required CI in both
   repositories. Local tests and a successful bundle are not independent review.
3. Review the security change: Cloudflare's outer email-OTP gate and worker JWT
   email allowlist become Auth0 SDK sessions and the same seven verified-email invitations.
   This removes the old outer gate on the new host; correctness now depends on
   both new Workers, route coverage, secret custody and per-request authorization.
   Alternatives are retaining Cloudflare Access or using it during a restricted
   rehearsal. Do not remove the old host's Access policy during migration.
4. Prove real Google/GitHub/email-password registration, callback and logout;
   existing-viewer access; uninvited and logged-out denial; direct asset/download
   protection; WebSocket origin/expiry; publisher authentication; source freshness;
   content classification; and disabled alternate endpoints on the new host.
   Verify any MFA/passkey claim upstream. Do not trigger codes for other people.
5. Freeze exact releases and live before-images, obtain cutover authority, then
   activate the reviewed replacement while retaining the protected old route.
   Revert by disabling new routes and restoring the preserved configuration;
   never open access as a recovery shortcut.
6. Only after replacement acceptance, obtain exact retirement approval. Retire
   dedicated old DNS/routes/Workers/Access support and the old publisher endpoint
   only when ownership and zero remaining consumers are proved. Preserve shared
   Auth0/Cloudflare resources, source history, telemetry and any required durable
   data. An old-looking resource name is not evidence that deletion is safe.

Local verification covers authorization/routing, SDK encrypted-cookie handling,
legacy security regressions and browser-compatible bundles. Live Auth0 login,
Cloudflare runtime behavior and production cutover remain unverified.

h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk:
https://cheerlights.com/live/. Assisted-by: Briar.

### Authentication route ownership

The polycam Worker is the production owner of /auth/* through the explicit more-specific route. The ambient handler implements the same protocol only for isolated tests and candidate previews; it is not an additional production auth owner. The cutover check must verify actual route precedence and identical Auth0 client, host-only cookie names, session key and callback URL across the two Workers. Do not cut over if those settings differ. The authentication and authorization protocol must stay aligned; Ambient derivatives retain the P0 Hans attribution; the separate Polycam project's AGENTS.md records Alex's explicit 13 December 2026 attribution exception, which remains binding.

The builder validates non-secret settings only. Omit runtime secrets from the settings file and install them separately as Worker secrets. DIGITALTWINS_ACCESS must be explicitly present and nonempty. Existing room rules must remain private with exactly seven unique approved email invitations and empty subjects arrays; missing required rules fail closed.


### Shared Briar account integration candidate

Account labels are generic Briar controls. The main site uses its existing Briar Web client; the Digital Twins client uses the same tenant and its own host-only cookies. Both Workers must include site-logout.mjs and receive the same dedicated BRIAR_LOGOUT_SECRET (64 lowercase hex characters) through Worker secrets, also installed in the main-site service. The build remains secret-free. Both clients require the exact allowed logout destination https://briar.codes/?signedout=1. The signed, browser-bound sign-out handshake clears both host sessions before ending the Auth0 session. Preserve callback/route ownership as documented above.

This change is not yet a production acceptance claim: real-provider SSO, both-host cookie handling, open-tab navigation and closure of established live sockets still require verification and completion. Main-site source is agent-skills-exchange/briar-body, web/. Its avatar permissions are independent of room permissions.

New-host live sockets expire after at most 60 seconds (or sooner at session expiry), then reconnect through the current invitation policy. Policy removal therefore has a bounded propagation delay rather than waiting for the one-hour login session. Browser sign-out clears local cookies and closes cooperative tabs; stolen-session all-device revocation is not provided. Legacy socket behavior is unchanged.
