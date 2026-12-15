# Checkpoint 48 — lexical public-search discovery ranking
December 15, 2026

208 callable operations retained. The approved public-web route now
orders displayable search results by distinct query terms visible in
title plus snippet, then title alone, with original provider position
as tie-breaker. Reports show provider position, coverage, title-only
coverage and missing terms. Below the two-thirds (rounded up, at least
one) lexical threshold, a result is labeled low coverage, not removed.
For no substantive terms, provider order is retained and the ranking
is labeled unavailable. The Crossref and public-web routes share the
existing bounded Unicode/case normalization, explicit English
scaffolding exclusions and mechanical plural matching. Crossref's
filter and verification behavior are unchanged.

Exact NFKC, casefold and whitespace-normalized repeated snippets are
flagged as not independent support. This is duplicate-text detection,
not syndication, provenance or publisher-independence verification.
The original five-row inspection bound, query-specific approval,
single search request, safe link policy, report artifact comparison,
and no model/page-fetch behavior are retained. Ranking is derived from
the validated records and query; existing artifacts remain compatible.

Controlled benchmark: 16 synthetic five-result sets, each with one
intended best lexical match. Four relevant-first controls and twelve
deliberately weak-first cases. Original provider order: 4/16 intended
matches first; revised ranking: 16/16. All 80 valid rows preserved.
Eight additional test methods cover this comparison, title tie-breaks,
combined fields, whole-word matching, empty topics, alternate wording,
repeated snippets, request bounds, artifact mismatch and negation.

This is a constructed lexical ranking test, not real-world search
relevance or reasoning performance. Synonyms, acronyms, negation,
misleading keyword matches, article content, publisher independence,
publication date and real claim accuracy are not resolved. No real
web queries, external models, physical iPad testing or model training.
