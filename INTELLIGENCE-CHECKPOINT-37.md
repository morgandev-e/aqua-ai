# Checkpoint 37 — public and academic research record integrity

208 callable operations retained. Public web discovery still requires
its separate approved Brave request and configured key. Discovery now
records inspected, invalid, duplicate and beyond-budget result counts.
Root URLs with hostname case differences or absent slash are treated as
the same link; paths remain case sensitive. Explicit ports (including
zero and empty ports) and malformed percent escapes are rejected. Reports
show unique hostnames and normalized snippets, explicitly not independent
sources, verified dates, full text or corroboration. A query hash binds
stored summary to the submitted topic; counts must reconcile, and validation
and report artifacts must agree. This is local consistency, not provider
signature authentication. Old interrupted public discovery runs may need
to restart because the artifact schema changed.

Crossref discovery validates DOI syntax, rejects ambiguous path segments
and invalid publication metadata, discards conflicting duplicate DOI
records, and validates persisted result shape, relevance and uniqueness
before any follow-up request. Maximum three DOI lookups plus one search;
oversized, invalid, duplicated or off-topic persisted inputs are rejected
before dispatch. Only identical title/DOI/year metadata from the second
lookup is reported. Reports explicitly remain publication metadata, not
reviewed findings, corrections, retractions or publisher credibility.
The stored results and report are not a proof of provider authenticity.

Seven new automated test methods cover URL edge cases, duplicate and
invalid counts, query binding, malformed DOI and publication metadata,
pre-dispatch request bounds, duplicate conflicts, second-lookup mismatch,
report validation and four-request actual runtime dispatch with mocked
transport. All 26 focused research/runtime tests passed.

No live Brave/Crossref, Gemini/Groq or OpenRouter calls, no actual webpages
fetched, no source truth/authentication claim, no model training and no
physical iPad test. Mocked provider responses assess behavior, not live
provider reliability or result quality. Current external credentials and
direct physical-device validation remain pending.
