# Checkpoint 25 — permissioned public web discovery
Aqua has three newly callable operations: public_search, public_validate and
public_report. These are a real sequential workflow, not three independent models.
No changes to other team's iPhone, OpenRouter, autonomous workforce or model training.

- Explicit `public-web: topic` route. The previous Crossref route is unchanged.
- Desktop host must enable --web and configure AQUA_BRAVE_KEY. The browser shows
  the exact query, destination, one-call budget and possible charges; approval
  ticket is bound to request and mode, expires and is single use.
- One fixed HTTPS Brave Search endpoint, key in server-only header; no redirects,
  retries, arbitrary fetches, model execution, previous conversation or files.
- At most five provider records are considered; duplicate links, malformed
  records, non-HTTPS, userinfo, explicit ports, queries, fragments and local-style
  hosts are rejected. Valid text is bounded and Markdown-escaped. The filter is
  syntactic, not a guarantee of a public DNS destination or safe web page.
- The validator verifies structure and the report checks exact record equality;
  neither checks actual factual claims, authorship, publication date, or content
  on the linked pages. Search-index snippets are explicitly labeled unverified.
  No live Brave requests occurred; fixture tests exercise the server route and
  verify that a single request is recorded. There is no implied free tier.
- User still needs a privately configured Gemini/Groq key and verified model IDs
  for the checkpoint 24 probes; physical iPad remains pending.
- Next: evaluate precision on a real authorized search account, add source
  freshness/evidence retrieval separately, and continue PDF and engineering
  intelligence. Do not install a new framework before it demonstrates a benefit.

Official protocol reference:
https://api-dashboard.search.brave.com/api-reference/web/search/get

## Tests
Full operation suite: 421 tests, all passing; all 203 operations observed
successfully dispatched. JavaScript syntax and connection tests pass.
Public web tests include one-request accounting, disabled/missing configuration,
changed query/mode, consumed ticket, separation from Crossref, malformed and
duplicate results, unsafe URLs, altered artifact, cancellation and remote
failure with no fallback. Tests use synthetic responses, not live search.
