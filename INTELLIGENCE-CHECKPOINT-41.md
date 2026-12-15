# Checkpoint 41 — same-page connection epochs and secure document recovery

208 callable operations retained. Shared mode previously reused a constant
JavaScript marker for all HttpOnly cookie sessions, so a late forbidden
or successful response could affect a newly paired session in the same
page. Each successful pairing now gets a fresh, noncredential Symbol
identity; request completion compares the captured identity before updating
state. The server remains responsible for auth, real cookies stay HttpOnly
and no bearer token is exposed. Chat shares one in-progress connection
prompt; same-page pair/logout transitions cannot run concurrently, and
the synced-run trigger cannot launch duplicate dialogs while opening.
This does not solve cross-tab cookie replacement or browser-specific cookie
behavior.

Temporary 5xx or 429 responses on observations retry at most twice with
existing bounded backoff. Mutations are never automatically replayed and
report unknown outcome instead, because a server error can follow a commit.
A 403 rejects the current session; stale status is ignored. The code does
not automatically retry pairing or approval. No remote capability or
permission widening.

Node transport regression now includes stale denied/successful replies
after re-pair, three temporary status recovery cases, no-replay writes,
and recovery exhaustion. Real loopback HTTPS integration test uses two
independent cookie jars and an explicitly trusted throwaway certificate,
synthetic supplied PDF text manifest, encrypted storage, injected transient
503, exact split-span report, host restart, per-client logout, fresh pair,
shared delete and global revoke. Six focused device/sync tests passed.
No live web/model calls.

Attempted actual Chromium touch emulation with existing harness; installed
wrapper points to missing /usr/lib/chromium/chromium, so browser emulation
did not run. Actual PDF parsing on iPad, physical Safari, private Wi-Fi
deployment, and external provider testing remain unverified. The test
exercises the backend with extracted-text manifests, not actual iPad PDF
extraction. Updated physical-device checklist provides manual steps.
