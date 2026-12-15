# Checkpoint 49 — physical-page evidence audit
208 callable operations retained. Local document verification now
attributes matched query tokens to each exact verified excerpt (line
and original character offset). For a PDF manifest, it also records
physical pages with at least one retained token, all retained tokens
in extracted text, all retained tokens visible in verified excerpts,
and full-token pages not fully represented by excerpts. The report
shows exact counts, up to eight page numbers per category and the
number omitted. Plain-text sources do not acquire fabricated pages;
printed page labels and metadata do not count as textual evidence.
A context-only numeric continuation is explicitly labeled as containing
no matched query token.

The same original-line FTS highlights used for lexical coverage are
reused; there is no new extraction, search request or model invocation.
The existing excerpt budget, selection algorithm, exact span checks,
and contiguous/distributed distinction are preserved. A page with all
terms may still contain unrelated or distant passages. This is neither
verification of a numeric or temporal relation nor semantic entailment.

Eight new test methods cover reporting-period examples, unselected
full-token pages, cross-page and distant same-page matches, exact
excerpt context, untrusted printed labels, report bounds, a 36-case
seeded five-page oracle, runtime integration and tamper rejection.
All 36 page-oracle cases matched expected physical-page sets.
Compared to checkpoint 48, page audit and per-excerpt term attribution
are new diagnostics, not an increase in retrieval or factual accuracy.
The fixtures are extracted-text manifests, not PDF extraction or OCR
benchmarks. No physical iPad, live web/API requests or model training.
