# Checkpoint 35 — document retrieval proximity and diversity

208 callable operations retained. The existing document workflow still
returns exact page-scoped excerpts, not a synthesized answer. Retrieval
now prefers compact visible term clusters on a line, preserving the
coverage-first ranking. Where coverage and continuation priority match,
a candidate with previously unseen normalized excerpt text is preferred
to another repeated excerpt. This does not remove evidence or claim
distinct source independence. Short decimal tokens in queries (e.g.
"section 2") are retained and matched through the same FTS tokenizer.
Other short words remain excluded. Numeric punctuation is still tokenized,
not interpreted as a financial value or unit.

Exact source offsets, 260-character excerpts, physical page boundaries,
same-page contiguous context expansion and the original verification
path remain intact. Proximity uses actual visible matched term spans
and never joins across pages. Historical selection artifacts may need
rerunning after this ranker change.

## Measured against the frozen checkpoint-34 ranker
The test-only original ranker is tests/document_rank_checkpoint34.py.
A fixed seed shuffles manufactured candidate pages. Twelve cases per
category; success means the designated fixture passage is present within
the same excerpt budget. Baseline short-number queries reproduce the former
term filter. These are targeted synthetic regressions, not independent,
blind or real-PDF quality results.

| Category | Before | After |
|---|---:|---:|
| Tight phrase vs scattered repetitions | 0/12 | 12/12 |
| Repeated headings vs relevant sentence | 0/12 | 12/12 |
| Short-number section selection | 2/12 | 12/12 |
| Late passage in long line (control) | 12/12 | 12/12 |
| Total | 14/48 | 48/48 |

Six additional test methods cover the above, exact citation spans,
network-denied workflow dispatch, and seeded comparison. All 23 focused
document/probe tests passed. The previous 36-case context benchmark is
included in those checks.

No natural-language semantic retrieval, OCR, publisher authentication,
model inference or model training. No live Gemini/Groq API or physical
iPad testing was performed. Numeric tokens and proximity are lexical
signals, not proof a source supports a proposition.
