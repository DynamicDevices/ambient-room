// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {fileURLToPath} from 'node:url';
import {accessPolicy} from '../cloudflare/digitaltwins-auth.mjs';

// Build inputs are non-secret. Runtime credentials are installed separately.
export function digitaltwinsSettings(settings) {
  if (settings.AUTH0_DOMAIN !== 'briar.uk.auth0.com' ||
      !/^[a-zA-Z0-9_-]{16,128}$/.test(settings.AUTH0_CLIENT_ID || '')) throw new Error('Missing Auth0 public settings');
  if (settings.DIGITALTWINS_ACCESS == null) throw new Error('Explicit access policy required');
  const policy = accessPolicy(settings.DIGITALTWINS_ACCESS);
  if (!Object.keys(policy).length) throw new Error('Nonempty access policy required');
  if (typeof settings.DIGITALTWINS_STOP_AT !== 'string' || !Number.isFinite(Date.parse(settings.DIGITALTWINS_STOP_AT))) throw new Error('Explicit approved stop time required');
  return {
    name: 'digitaltwins-ambient',
    main: fileURLToPath(new URL('../cloudflare/digitaltwins-worker.mjs',import.meta.url)),
    routes: [{pattern:'digitaltwins.briar.codes',custom_domain:true}],
    vars: {AUTH0_DOMAIN:settings.AUTH0_DOMAIN, AUTH0_CLIENT_ID:settings.AUTH0_CLIENT_ID,
      DIGITALTWINS_ACCESS:policy, DIGITALTWINS_STOP_AT:settings.DIGITALTWINS_STOP_AT},
  };
}
