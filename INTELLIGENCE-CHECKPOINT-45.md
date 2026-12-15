# Checkpoint 45 — shared device page session binding
December 15, 2026

208 callable operations retained. In the encrypted private HTTPS shared
workspace, pairing returns a domain-separated 128-bit page binding derived
from the HttpOnly credential, not the credential or stored digest itself.
The binding does not authorize anything alone. A reload obtains it through
authenticated health; all other shared-mode commands require both cookie
authentication and the matching page binding. Old page commands with the
new cookie and old binding are rejected before dispatch. The in-memory
browser page object remains the same for its lifetime and is never stored
in browser storage. Local and isolated device bearer mode remain separate.

A successful re-pair with a currently valid cookie replaces its previous
server session within the existing database transaction, even at the four
slot limit. Other sessions are unchanged. Logout revokes the server
credential but no longer sends a cookie deletion header: a delayed logout
response must not erase a more recent pairing cookie. The revoked cookie
is inert and is overwritten on pairing or expires. Failed pair attempts
do not replace the session. Refresh after a stale-page rejection may adopt
the currently authenticated owner's session. Not a multi-user isolation
mechanism; all paired owner devices intentionally share saved runs.

Real loopback TLS regression: four filled session slots, old cookie
revocation, tag-only/missing-tag rejection, seven stale commands rejected
(health/list/preview/start/delete/cancel/logout), no stale cookie deletion,
separate client retained, correct authenticated logout, no duplicate job.
The existing sync/document tests now use the tag and still exercise
encrypted restart, read-only recovery and PDF-text manifest sync.
Node fixtures check health bootstrap, missing tag, late page identity,
malformed pair response, no mutation replay and mismatched health tags.

Limitations: same-origin pages share a cookie. In-flight reads already
authorized before re-pairing can finish; simultaneous pair responses
across tabs can race, and the browser's last cookie may win. This change
does not coordinate browser tabs or claim arbitrary concurrent pair order.
Existing shared-mode custom clients must use the new header. Reload
the page after upgrading the server. Physical iPad Safari, actual device
PDF rendering, real private Wi-Fi deployment, and live providers remain
unverified. No new external calls or model training.
