# Checkpoint 44 — research topic coverage
December 15, 2026

208 callable operations retained. The Crossref route now requires at
least two-thirds of distinct substantive query terms (rounded up, at least
one) to match each candidate title. Query scaffolding is excluded; case
and Unicode compatibility normalization and limited mechanical English
plural variants are used. This is not stemming, synonym resolution,
negation detection, article reading, semantic ranking or fact checking.
A query with only excluded words stops before transport. The same gate
is applied when validating stored records before a DOI lookup or report.
Each reported candidate lists matched and missing terms; the report
warns that even matching titles may not be relevant in meaning.
Academic titles use the public discovery Markdown escaping routine.

Controlled comparison with checkpoint 43 on 20 deliberately constructed
topic/title pairs (11 intended lexical matches and 9 nonmatches):
- prior single-word gate: TP 11, FP 7, FN 0, TN 2
- new coverage gate: TP 11, FP 0, FN 0, TN 9

These are targeted development fixtures, not a held-out or representative
web relevance benchmark. Stricter coverage can discard genuinely relevant
papers using synonyms, abbreviations, translated titles or different
wording; users may need to refine queries. Publication metadata continues
to be rechecked by DOI, not independently verified against the publisher.

Seven tests cover the fixture matrix, surface variants, partial coverage
reporting, weak artifact rejection before transport, empty topic rejection,
approved runtime call bounds, and markup/semantic caveats. No changes to
Brave search dispatch logic, API authorization, external model configuration,
or model weights. No live web queries or physical iPad checks were made.
Previously interrupted Crossref jobs with weak titles may need restarting.
