# Digital twins migration candidate

This candidate moves the ambient experience to `digitaltwins.briar.codes` with
Auth0 login. It does not deploy or retire the existing site. The companion
`DynamicDevices/polycam-rooms` candidate owns `/auth/*` and the two existing
polycam room paths. Keep private scan assets in that private repository.

## Login and room access

Use a dedicated **Regular Web Application** in `briar.uk.auth0.com`, on Auth0
Free, with Google, GitHub and email/password connections. Configure exactly
`https://digitaltwins.briar.codes/auth/callback` as its callback and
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
`ambient-room`, `alsoldroom`, `alsnewroom`. Each rule has `visibility` and
`subjects`. `private` permits only explicitly assigned Auth0 `sub` identities;
`registered` permits any authenticated identity with verified email. Missing
rules deny access. Example with no viewers:

```json
{"ambient-room":{"visibility":"private","subjects":[]}}
```

All existing rooms remain private pending Alex's classification. Registration
does not grant private access or administration. Before cutover, bind each of
the seven existing viewers to their intended verified identity and prove access
to the correct rooms. Never infer account ownership by matching an email across
providers. The private membership mapping is not source or review material.

Policies are evaluated for every asset/download and WebSocket upgrade. An
existing WebSocket lasts at most until its session or deployment deadline;
removing a policy entry does not retroactively close an established socket.
Stateless sessions do not offer provider back-channel logout. Local logout
clears the browser's session; policy removal blocks subsequent private requests.
These are explicit production review considerations, not claims of immediate
global session revocation.

## Deployment candidate

The ambient builder accepts `--room --digitaltwins` and a private settings file.
It outputs a separate allowlisted asset package, corresponding source, integrity
manifest and configuration for `digitaltwins-ambient`. The legacy mode remains
available. The new custom domain is `digitaltwins.briar.codes`; the companion
Worker's more-specific routes handle `/auth/*` and `/polycam/...`.

Generate `AUTH0_SESSION_SECRET` as 32 cryptographically random bytes encoded as
64 lowercase hex characters using the approved secret tooling; never print it.
Generate a separate `BRIAR_LOGOUT_SECRET` in the same format, shared with the main site and companion Worker.
Inject `AUTH0_CLIENT_SECRET`, `AUTH0_SESSION_SECRET`, `BRIAR_LOGOUT_SECRET` and `LAMP_PUBLISH_KEY` as
Worker secrets. Do not put them in Wrangler vars or the served source download.
The generated config contains `AUTH0_DOMAIN`, `AUTH0_CLIENT_ID`, the private
access policy and an explicit `DIGITALTWINS_STOP_AT`. Missing/expired stop time
denies viewer and publisher traffic. The legacy trial is never silently renewed.

Human login does not authenticate the publisher. Its new endpoint is
`https://digitaltwins.briar.codes/state`, preserving the existing HMAC, bounded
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
   email allowlist become Auth0 SDK sessions and stable-subject resource policy.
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

The polycam Worker is the production owner of /auth/* through the explicit more-specific route. The ambient handler implements the same protocol only for isolated tests and candidate previews; it is not an additional production auth owner. The cutover check must verify actual route precedence and identical Auth0 client, host-only cookie names, session key and callback URL across the two Workers. Do not cut over if those settings differ. The shared auth implementation differs only in its repository-specific licence header.

The builder validates non-secret settings only. Omit runtime secrets from the settings file and install them separately as Worker secrets. DIGITALTWINS_ACCESS must be explicitly present and nonempty. The existing scan rules must remain private with exactly seven unique approved subjects; absent rules continue to deny access.


### Shared Briar account integration candidate

Account labels are generic Briar controls. The main site uses its existing Briar Web client; the Digital Twins client uses the same tenant and its own host-only cookies. Both Workers must include site-logout.mjs and receive the same dedicated BRIAR_LOGOUT_SECRET (64 lowercase hex characters) through Worker secrets, also installed in the main-site service. The build remains secret-free. Both clients require the exact allowed logout destination https://briar.codes/?signedout=1. The signed, browser-bound sign-out handshake clears both host sessions before ending the Auth0 session. Preserve callback/route ownership as documented above.

This change is not yet a production acceptance claim: real-provider SSO, both-host cookie handling, open-tab navigation and closure of established live sockets still require verification and completion. Main-site source is agent-skills-exchange/briar-body, web/. Its avatar permissions are independent of room permissions.
