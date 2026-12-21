// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
// Scheduling headroom, not authority: signature/revocation/identity/bindings
// remain verified on every call. Existing work must not reserve a NEW780s run.
export function requireAuthorityWindow(expiresAt,minimumRemainingMs=780000,now=Date.now()){
 assert(Number.isSafeInteger(minimumRemainingMs)&&minimumRemainingMs>0,'Positive bounded operation budget required');
 const expiry=Date.parse(expiresAt);assert(Number.isFinite(expiry)&&Number.isFinite(now));
 assert(now+minimumRemainingMs<expiry,'Insufficient remaining authority for this operation');
}
