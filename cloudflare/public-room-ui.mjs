// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. Account controls for public rooms; never grant private access.
import {publicWatchHTML, publicWatchCSP} from './site-session-ui.mjs';
export async function publicRoomHTML(html, request, env, authenticate, csp) {
  let signedIn = false;
  if (/(?:^|;\s*)__Host-dt_session[._=]/.test(request.headers.get('Cookie') || '')) {
    try {
      const auth = await authenticate(request, env);
      signedIn = !!auth.user && !auth.response;
    } catch { /* An invalid session must not block a public room. */ }
  }
  const path = new URL(request.url).pathname;
  const controls = signedIn
    ? '<form method="post" action="/auth/logout"><span>Signed in</span> <button class="briar-account" type="submit">Sign out</button></form>'
    : '<a class="briar-account" href="/auth/login?returnTo='+encodeURIComponent(path)+'">Sign in</a>';
  const slot = /<div data-briar-room-session>[\s\S]*?<\/div>/;
  if (slot.test(html)) html = html.replace(slot, '<div data-briar-room-session>'+controls+'</div>');
  else html = html.replace('</header>', '<div data-briar-room-session>'+controls+'</div></header>');
  if (signedIn) { html = publicWatchHTML(html); csp = publicWatchCSP(csp); }
  return {html, csp};
}
